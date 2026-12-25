"""Deterministic workflow state machine: plan -> validate -> generate -> evaluate -> retry/manual."""

from __future__ import annotations

import inspect
import threading
import time
from typing import Any

from pydantic import BaseModel, Field

from studio.adapters.base import AdapterCancelledError
from studio.agents.roles import (
    ManualFallbackReviewer,
    PlannerProtocol,
    ProductionPlan,
    ReviewerProtocol,
    RuleBasedPlanner,
    build_generation_request,
)
from studio.domain.models import (
    Character,
    JobStatus,
    Review,
    ReviewVerdict,
    WorkflowRun,
)
from studio.scheduler.runner import Scheduler
from studio.storage.repository import Repository


class WorkflowRunRequest(BaseModel):
    brief: str = Field(min_length=3, max_length=2000)
    model_id: str = "z-image-turbo-q4"
    shot_count: int = Field(default=3, ge=1, le=8)
    max_retries: int = Field(default=2, ge=0, le=2)
    width: int = Field(default=512, ge=256, le=2048)
    height: int = Field(default=512, ge=256, le=2048)
    base_seed: int = Field(default=42, ge=0)
    character_id: str | None = None
    project_id: str | None = None


def _supports_kwarg(fn: Any, name: str) -> bool:
    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        return False
    return name in sig.parameters or any(
        p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()
    )


class WorkflowEngine:
    """Runs bounded, deterministic multi-shot campaigns with human approval gating."""

    def __init__(
        self,
        repo: Repository,
        scheduler: Scheduler,
        *,
        planner: PlannerProtocol | None = None,
        reviewer: ReviewerProtocol | None = None,
        job_timeout_s: float = 180.0,
    ) -> None:
        self.repo = repo
        self.scheduler = scheduler
        self.planner: PlannerProtocol = planner or RuleBasedPlanner()
        self.reviewer: ReviewerProtocol = reviewer or ManualFallbackReviewer()
        self.job_timeout_s = job_timeout_s

    def execute(
        self,
        req: WorkflowRunRequest,
        *,
        cancel_event: threading.Event | None = None,
        existing_run: WorkflowRun | None = None,
        on_event: Any | None = None,
    ) -> dict[str, Any]:
        character: Character | None = None
        if req.character_id:
            chars = {c.id: c for c in self.repo.list_characters()}
            character = chars.get(req.character_id)
            if character is None:
                raise ValueError(f"Character '{req.character_id}' not found")

        run = existing_run or self.repo.create_workflow_run(
            WorkflowRun(
                project_id=req.project_id,
                character_id=req.character_id,
                brief=req.brief,
                status="running",
                retry_count=0,
                max_retries=min(req.max_retries, 2),
                plan={},
            )
        )
        if on_event:
            on_event("workflow_updated", run.model_dump(mode="json"))

        if cancel_event and cancel_event.is_set():
            updated = self.repo.update_workflow_run(run.id, status="cancelled", retry_count=0)
            return {
                "workflow_run": (updated or run).model_dump(mode="json"),
                "plan": {},
                "shots": [],
            }

        plan_kwargs: dict[str, Any] = {
            "model_id": req.model_id,
            "shot_count": req.shot_count,
            "character": character,
            "base_seed": req.base_seed,
            "width": req.width,
            "height": req.height,
        }
        if _supports_kwarg(self.planner.plan, "cancel_event"):
            plan_kwargs["cancel_event"] = cancel_event

        try:
            plan: ProductionPlan = self.planner.plan(req.brief, **plan_kwargs)
        except AdapterCancelledError:
            updated = self.repo.update_workflow_run(run.id, status="cancelled", retry_count=0)
            return {
                "workflow_run": (updated or run).model_dump(mode="json"),
                "plan": {},
                "shots": [],
            }

        if cancel_event and cancel_event.is_set():
            updated = self.repo.update_workflow_run(run.id, status="cancelled", retry_count=0)
            return {
                "workflow_run": (updated or run).model_dump(mode="json"),
                "plan": plan.model_dump(mode="json"),
                "shots": [],
            }

        self.repo.update_workflow_plan(run.id, plan.model_dump(mode="json"))
        if on_event:
            current = self.repo.get_workflow_run(run.id) or run
            on_event("workflow_updated", current.model_dump(mode="json"))

        shot_outcomes: list[dict[str, Any]] = []
        total_retries = 0
        final_status = "awaiting_human_review"

        for shot in plan.shots:
            if cancel_event and cancel_event.is_set():
                final_status = "cancelled"
                break

            prompt = shot.prompt
            outcome: dict[str, Any] = {
                "shot_index": shot.index,
                "title": shot.title,
                "attempts": [],
                "verdict": ReviewVerdict.MANUAL.value,
                "asset_id": None,
            }

            for attempt in range(run.max_retries + 1):
                if cancel_event and cancel_event.is_set():
                    final_status = "cancelled"
                    break

                gen_req = build_generation_request(
                    plan,
                    shot,
                    workflow_run_id=run.id,
                    prompt_override=prompt,
                    seed_offset=attempt * 100,
                    idempotency_key=f"{run.id}-shot{shot.index}-att{attempt}",
                )
                job, _ = self.scheduler.enqueue_generation(gen_req)
                finished = self._wait_for_job(job.id, cancel_event=cancel_event)

                if cancel_event and cancel_event.is_set():
                    final_status = "cancelled"
                    break

                if finished.status != JobStatus.SUCCEEDED or not finished.asset_id:
                    outcome["attempts"].append(
                        {
                            "attempt": attempt,
                            "job_id": finished.id,
                            "status": finished.status.value,
                            "error_code": finished.error_code,
                        }
                    )
                    outcome["verdict"] = ReviewVerdict.MANUAL.value
                    break

                asset = self.repo.get_asset(finished.asset_id)
                if asset is None:
                    outcome["attempts"].append(
                        {
                            "attempt": attempt,
                            "job_id": finished.id,
                            "status": "failed",
                            "error_code": "ASSET_MISSING",
                        }
                    )
                    outcome["verdict"] = ReviewVerdict.MANUAL.value
                    break

                try:
                    eval_kwargs: dict[str, Any] = {"character": character}
                    if _supports_kwarg(self.reviewer.evaluate, "cancel_event"):
                        eval_kwargs["cancel_event"] = cancel_event
                    if (
                        character is not None
                        and character.reference_asset_ids
                        and _supports_kwarg(self.reviewer.evaluate, "reference_image_paths")
                    ):
                        from studio.storage.assets import safe_resolve

                        ref_paths = []
                        for ref_id in character.reference_asset_ids[:2]:
                            ref_asset = self.repo.get_asset(ref_id)
                            if ref_asset is not None:
                                ref_paths.append(
                                    safe_resolve(
                                        self.scheduler.settings.assets_dir,
                                        ref_asset.relative_path,
                                    )
                                )
                        eval_kwargs["reference_image_paths"] = ref_paths
                    review = self.reviewer.evaluate(req.brief, shot, asset, **eval_kwargs)
                except AdapterCancelledError:
                    final_status = "cancelled"
                    break
                except Exception as exc:
                    # Never auto-approve on reviewer failure.
                    review = Review(
                        asset_id=asset.id,
                        verdict=ReviewVerdict.MANUAL,
                        issues=[f"Reviewer failed: {exc}"],
                        evidence=[],
                        suggested_changes=[],
                        scores=None,
                        reviewer_model="error-fallback",
                    )
                self.repo.create_review(review)

                outcome["attempts"].append(
                    {
                        "attempt": attempt,
                        "job_id": finished.id,
                        "asset_id": asset.id,
                        "verdict": review.verdict.value,
                        "reviewer_model": review.reviewer_model,
                    }
                )
                outcome["asset_id"] = asset.id
                outcome["verdict"] = review.verdict.value

                if review.verdict == ReviewVerdict.RETRY and attempt < run.max_retries:
                    total_retries += 1
                    rev_kwargs: dict[str, Any] = {}
                    if _supports_kwarg(self.planner.revise_prompt, "cancel_event"):
                        rev_kwargs["cancel_event"] = cancel_event
                    try:
                        prompt = self.planner.revise_prompt(shot, review, attempt + 1, **rev_kwargs)
                    except AdapterCancelledError:
                        final_status = "cancelled"
                        break
                    continue
                break

            shot_outcomes.append(outcome)
            if final_status == "cancelled":
                break

        # Final atomic check so cancelled workflows can never revert to awaiting_human_review.
        if cancel_event and cancel_event.is_set():
            final_status = "cancelled"

        updated = self.repo.update_workflow_run(
            run.id,
            status=final_status,
            retry_count=total_retries,
        )
        return {
            "workflow_run": (updated or run).model_dump(mode="json"),
            "plan": plan.model_dump(mode="json"),
            "shots": shot_outcomes,
        }

    def _wait_for_job(
        self,
        job_id: str,
        *,
        cancel_event: threading.Event | None = None,
    ):
        terminal = {
            JobStatus.SUCCEEDED,
            JobStatus.FAILED,
            JobStatus.CANCELLED,
            JobStatus.INTERRUPTED,
        }
        deadline = time.monotonic() + self.job_timeout_s
        while time.monotonic() < deadline:
            if cancel_event and cancel_event.is_set():
                self.scheduler.cancel_job(job_id)
            job = self.repo.get_job(job_id)
            if job and job.status in terminal:
                return job
            time.sleep(0.05)
        self.scheduler.cancel_job(job_id)
        job = self.repo.get_job(job_id)
        if job is None:
            raise RuntimeError(f"Job '{job_id}' vanished while waiting")
        return job
