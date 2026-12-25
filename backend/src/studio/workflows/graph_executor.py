"""Real DAG compiler & executor for Phase 5 Visual Workflow Studio graphs."""

from __future__ import annotations

import inspect
import threading
import time
from typing import Any, Callable

from studio.adapters.base import AdapterCancelledError
from studio.adapters.photoagent import (
    PHOTOAGENT_MODEL_ID,
    PHOTOAGENT_REVISION,
    PhotoAgentAdapter,
)
from studio.adapters.seedvr2 import (
    SEEDVR2_MODEL_ID,
    SEEDVR2_REVISION,
    SeedVR2Adapter,
)
from studio.audio.service import AudioExecutionService
from studio.agents.roles import (
    ManualFallbackReviewer,
    PlannerProtocol,
    ReviewerProtocol,
    RuleBasedPlanner,
    ShotSpec,
)
from studio.agents.runtime import AgentRuntimeService
from studio.domain.models import Character, GenerationRequest, JobStatus, Review, ReviewVerdict
from studio.scheduler.runner import Scheduler
from studio.storage.assets import safe_resolve
from studio.storage.repository import Repository
from studio.workflows.graph_schema import (
    GraphEdge,
    GraphNode,
    GraphNodeExecutionStatus,
    GraphNodeState,
    GraphRunRecord,
    GraphWorkflow,
    utc_now,
    validate_graph,
)


def _supports_kwarg(fn: Any, name: str) -> bool:
    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        return False
    return name in sig.parameters or any(
        p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()
    )


class GraphExecutor:
    """Executes validated DAG graphs sequentially through the global resource scheduler."""

    def __init__(
        self,
        repo: Repository,
        scheduler: Scheduler,
        agent_runtime: AgentRuntimeService,
        *,
        planner: PlannerProtocol | None = None,
        reviewer: ReviewerProtocol | None = None,
        photoagent: PhotoAgentAdapter | None = None,
        seedvr2: SeedVR2Adapter | None = None,
        on_event: Callable[[str, dict[str, Any]], None] | None = None,
        job_timeout_s: float = 240.0,
    ) -> None:
        self.repo = repo
        self.scheduler = scheduler
        self.agent_runtime = agent_runtime
        self.planner: PlannerProtocol = planner or RuleBasedPlanner()
        self.reviewer: ReviewerProtocol = reviewer or ManualFallbackReviewer()
        self.photoagent: PhotoAgentAdapter = photoagent or PhotoAgentAdapter()
        self.seedvr2: SeedVR2Adapter = seedvr2 or SeedVR2Adapter()
        self.audio_service = AudioExecutionService(repo=repo, scheduler=scheduler)
        self.on_event = on_event
        self.job_timeout_s = job_timeout_s

    def _emit_node(self, run: GraphRunRecord, state: GraphNodeState) -> None:
        run.node_states[state.node_id] = state
        self.repo.graphs.update_run(run)
        if self.on_event:
            self.on_event(
                "graph_node_updated",
                {
                    "run_id": run.id,
                    "graph_id": run.graph_id,
                    "node": state.model_dump(mode="json"),
                },
            )

    def _resolve_inputs(
        self,
        node: GraphNode,
        incoming_edges: list[GraphEdge],
        node_outputs: dict[str, dict[str, Any]],
        nodes_by_id: dict[str, GraphNode],
    ) -> tuple[dict[str, Any], bool]:
        """Return (resolved_inputs, should_skip)."""
        if not incoming_edges:
            return {}, False
        resolved: dict[str, Any] = {}
        active_edges = 0
        for e in incoming_edges:
            src_node = nodes_by_id.get(e.source_node_id)
            src_out = node_outputs.get(e.source_node_id)
            if src_out is None or src_out.get("__skipped__"):
                continue
            if e.source_port not in src_out:
                # If a conditional branch edge is inactive, skip this node.
                if src_node and src_node.type == "conditional":
                    return {}, True
                continue
            active_edges += 1
            resolved[e.target_port] = src_out[e.source_port]
        return resolved, active_edges == 0

    def _wait_job(self, job_id: str, cancel_event: threading.Event | None):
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
            j = self.repo.get_job(job_id)
            if j and j.status in terminal:
                return j
            time.sleep(0.05)
        self.scheduler.cancel_job(job_id)
        return self.repo.get_job(job_id)

    def execute(
        self,
        wf: GraphWorkflow,
        *,
        existing_run: GraphRunRecord | None = None,
        cancel_event: threading.Event | None = None,
    ) -> GraphRunRecord:
        available_models = {m.id for m in self.repo.list_models()}
        available_agents = {a.id for a in self.repo.agents.list_agents()}
        validation = validate_graph(
            wf.graph,
            available_models=available_models,
            available_agents=available_agents,
        )
        if not validation.valid:
            raise ValueError("; ".join(validation.errors))

        nodes_by_id = {n.id: n for n in wf.graph.nodes}
        incoming_map: dict[str, list[GraphEdge]] = {n.id: [] for n in wf.graph.nodes}
        for e in wf.graph.edges:
            incoming_map[e.target_node_id].append(e)

        run = existing_run or self.repo.graphs.create_run(
            GraphRunRecord(
                graph_id=wf.id,
                graph_version=wf.version,
                status="running",
                node_states={
                    n.id: GraphNodeState(node_id=n.id, status=GraphNodeExecutionStatus.QUEUED)
                    for n in wf.graph.nodes
                },
            )
        )
        node_outputs: dict[str, dict[str, Any]] = {}
        final_status = "succeeded"

        for nid in validation.execution_order:
            node = nodes_by_id[nid]
            if cancel_event and cancel_event.is_set():
                final_status = "cancelled"
                self._emit_node(
                    run,
                    GraphNodeState(node_id=nid, status=GraphNodeExecutionStatus.CANCELLED),
                )
                continue

            inputs, all_skipped = self._resolve_inputs(node, incoming_map[nid], node_outputs, nodes_by_id)
            if all_skipped:
                node_outputs[nid] = {"__skipped__": True}
                self._emit_node(
                    run,
                    GraphNodeState(
                        node_id=nid,
                        status=GraphNodeExecutionStatus.SKIPPED,
                        summary="Skipped by upstream branch",
                    ),
                )
                continue

            t0 = time.perf_counter()
            self._emit_node(
                run,
                GraphNodeState(node_id=nid, status=GraphNodeExecutionStatus.RUNNING),
            )
            try:
                out, state = self._run_node(node, inputs, run, wf, cancel_event)
                state.elapsed_ms = int((time.perf_counter() - t0) * 1000)
                node_outputs[nid] = out
                self._emit_node(run, state)
                if state.asset_id:
                    run.outputs[nid] = {"asset_id": state.asset_id, "summary": state.summary}
                if state.status == GraphNodeExecutionStatus.AWAITING_HUMAN_APPROVAL:
                    final_status = "awaiting_human_approval"
                    break
            except AdapterCancelledError:
                final_status = "cancelled"
                self._emit_node(
                    run,
                    GraphNodeState(
                        node_id=nid,
                        status=GraphNodeExecutionStatus.CANCELLED,
                        elapsed_ms=int((time.perf_counter() - t0) * 1000),
                        error="Cancelled by user",
                    ),
                )
                break
            except Exception as exc:
                final_status = "failed"
                run.error_message = str(exc)
                self._emit_node(
                    run,
                    GraphNodeState(
                        node_id=nid,
                        status=GraphNodeExecutionStatus.FAILED,
                        elapsed_ms=int((time.perf_counter() - t0) * 1000),
                        error=str(exc),
                    ),
                )
                break

        if cancel_event and cancel_event.is_set():
            final_status = "cancelled"
        run.status = final_status
        run.finished_at = utc_now()
        return self.repo.graphs.update_run(run)

    def resume_after_approval(
        self,
        wf: GraphWorkflow,
        run: GraphRunRecord,
        *,
        approved: bool,
        note: str = "",
        cancel_event: threading.Event | None = None,
    ) -> GraphRunRecord:
        """Resume a paused graph run after an explicit human approval or rejection."""
        if run.status != "awaiting_human_approval":
            raise RuntimeError(f"Graph run '{run.id}' is not awaiting human approval (status={run.status})")

        validation = validate_graph(
            wf.graph,
            available_models={m.id for m in self.repo.list_models()},
            available_agents={a.id for a in self.repo.agents.list_agents()},
        )
        if not validation.valid:
            raise ValueError("; ".join(validation.errors))

        nodes_by_id = {n.id: n for n in wf.graph.nodes}
        incoming_map: dict[str, list[GraphEdge]] = {n.id: [] for n in wf.graph.nodes}
        for e in wf.graph.edges:
            incoming_map[e.target_node_id].append(e)

        approval_nid = next(
            (nid for nid, st in run.node_states.items() if st.status == GraphNodeExecutionStatus.AWAITING_HUMAN_APPROVAL),
            None,
        )
        if approval_nid is None:
            raise RuntimeError(f"No awaiting_human_approval node found in run '{run.id}'")

        app_state = run.node_states[approval_nid]
        asset_id = app_state.asset_id or ""

        if not approved:
            app_state.status = GraphNodeExecutionStatus.CANCELLED
            app_state.summary = f"Rejected by user: {note}" if note else "Rejected by user"
            self._emit_node(run, app_state)
            run.status = "cancelled"
            run.error_message = app_state.summary
            run.finished_at = utc_now()
            return self.repo.graphs.update_run(run)

        # Mark approval node succeeded and seed persisted upstream outputs.
        app_state.status = GraphNodeExecutionStatus.SUCCEEDED
        app_state.summary = f"Approved {asset_id[:8]}" + (f" ({note})" if note else "")
        self._emit_node(run, app_state)

        node_outputs: dict[str, dict[str, Any]] = {}
        for nid, out_meta in run.outputs.items():
            if isinstance(out_meta, dict) and out_meta.get("asset_id"):
                aid = out_meta["asset_id"]
                if self.repo.audio.get_audio_asset(aid) is not None:
                    node_outputs[nid] = {"audio": aid}
                else:
                    node_outputs[nid] = {"image": aid}
        node_outputs[approval_nid] = {"image": asset_id}

        start_idx = validation.execution_order.index(approval_nid) + 1
        final_status = "succeeded"
        run.status = "running"
        self.repo.graphs.update_run(run)

        for nid in validation.execution_order[start_idx:]:
            node = nodes_by_id[nid]
            if cancel_event and cancel_event.is_set():
                final_status = "cancelled"
                self._emit_node(run, GraphNodeState(node_id=nid, status=GraphNodeExecutionStatus.CANCELLED))
                continue
            inputs, all_skipped = self._resolve_inputs(node, incoming_map[nid], node_outputs, nodes_by_id)
            if all_skipped:
                node_outputs[nid] = {"__skipped__": True}
                self._emit_node(run, GraphNodeState(node_id=nid, status=GraphNodeExecutionStatus.SKIPPED, summary="Skipped by upstream branch"))
                continue
            t0 = time.perf_counter()
            self._emit_node(run, GraphNodeState(node_id=nid, status=GraphNodeExecutionStatus.RUNNING))
            try:
                out, state = self._run_node(node, inputs, run, wf, cancel_event)
                state.elapsed_ms = int((time.perf_counter() - t0) * 1000)
                node_outputs[nid] = out
                self._emit_node(run, state)
                if state.asset_id:
                    run.outputs[nid] = {"asset_id": state.asset_id, "summary": state.summary}
                if state.status == GraphNodeExecutionStatus.AWAITING_HUMAN_APPROVAL:
                    final_status = "awaiting_human_approval"
                    break
            except Exception as exc:
                final_status = "failed"
                run.error_message = str(exc)
                self._emit_node(
                    run,
                    GraphNodeState(
                        node_id=nid,
                        status=GraphNodeExecutionStatus.FAILED,
                        elapsed_ms=int((time.perf_counter() - t0) * 1000),
                        error=str(exc),
                    ),
                )
                break

        run.status = final_status
        run.finished_at = utc_now()
        return self.repo.graphs.update_run(run)

    def _run_node(
        self,
        node: GraphNode,
        inputs: dict[str, Any],
        run: GraphRunRecord,
        wf: GraphWorkflow,
        cancel_event: threading.Event | None,
    ) -> tuple[dict[str, Any], GraphNodeState]:
        t = node.type
        p = node.params

        if t == "text_input":
            txt = str(p.get("text", "")).strip()
            return {"text": txt}, GraphNodeState(
                node_id=node.id, status=GraphNodeExecutionStatus.SUCCEEDED, summary=txt[:80]
            )

        if t == "campaign_brief":
            brief = str(p.get("brief", "")).strip()
            return {"text": brief}, GraphNodeState(
                node_id=node.id, status=GraphNodeExecutionStatus.SUCCEEDED, summary=brief[:80]
            )

        if t == "character_reference":
            cid = str(p.get("character_id", "")).strip()
            char = self.repo.get_character(cid) if cid else None
            summary = f"Character: {char.name}" if char else "No character selected"
            return {"character": char}, GraphNodeState(
                node_id=node.id, status=GraphNodeExecutionStatus.SUCCEEDED, summary=summary
            )

        if t == "prompt_generation":
            base = str(inputs.get("text") or p.get("text", "")).strip()
            char: Character | None = inputs.get("character")
            suffix = str(p.get("style_suffix", "")).strip()
            parts = [base]
            if char and char.appearance:
                parts.append(f"fictional synthetic character ({char.appearance})")
            if char and char.style:
                parts.append(char.style)
            elif suffix:
                parts.append(suffix)
            prompt = ", ".join(x for x in parts if x)
            return {"prompt": prompt}, GraphNodeState(
                node_id=node.id, status=GraphNodeExecutionStatus.SUCCEEDED, summary=prompt[:80]
            )

        if t == "creative_planner":
            brief = str(inputs.get("brief") or p.get("brief", "")).strip()
            char = inputs.get("character")
            kwargs: dict[str, Any] = {
                "shot_count": int(p.get("shot_count", 1)),
                "character": char,
            }
            if _supports_kwarg(self.planner.plan, "cancel_event"):
                kwargs["cancel_event"] = cancel_event
            plan = self.planner.plan(brief, **kwargs)
            first_prompt = plan.shots[0].prompt
            return {"plan": plan.model_dump(mode="json"), "prompt": first_prompt}, GraphNodeState(
                node_id=node.id,
                status=GraphNodeExecutionStatus.SUCCEEDED,
                summary=f"Planned {len(plan.shots)} shot(s)",
            )

        if t == "configured_agent":
            aid = str(p.get("agent_id", "prompt-engineer"))
            tool = str(p.get("tool", "format_prompt"))
            text_in = str(inputs.get("input") or p.get("input", ""))
            out, _ = self.agent_runtime.run_logged(
                aid,
                tool,
                lambda agent, eff_prompt: {"output": f"{text_in}"},
                input_payload={"input": text_in},
                project_id=wf.project_id,
                cancel_event=cancel_event,
            )
            return {"output": out["output"]}, GraphNodeState(
                node_id=node.id,
                status=GraphNodeExecutionStatus.SUCCEEDED,
                summary=f"Executed agent {aid}",
            )

        if t in {"image_generation", "image_editing"}:
            prompt = str(inputs.get("prompt") or p.get("prompt", "")).strip()
            source_asset_id = str(inputs.get("image", "")) if t == "image_editing" else None
            default_model = "flux2-klein-4b-q4" if t == "image_editing" else "z-image-turbo-q4"
            req = GenerationRequest(
                model_id=str(p.get("model_id", default_model)),
                prompt=prompt,
                width=int(p.get("width", 512)),
                height=int(p.get("height", 512)),
                steps=int(p.get("steps", 4 if t == "image_editing" else 9)),
                seed=int(p.get("seed", 42)),
                project_id=wf.project_id,
                source_asset_id=source_asset_id or None,
                idempotency_key=f"graph-{run.id}-{node.id}",
            )
            job, _ = self.scheduler.enqueue_generation(req)
            finished = self._wait_job(job.id, cancel_event)
            if not finished or finished.status != JobStatus.SUCCEEDED or not finished.asset_id:
                err = finished.error_message if finished else "job missing"
                raise RuntimeError(f"{t} failed: {err}")
            return {"image": finished.asset_id}, GraphNodeState(
                node_id=node.id,
                status=GraphNodeExecutionStatus.SUCCEEDED,
                asset_id=finished.asset_id,
                summary=f"Asset {finished.asset_id[:8]} ({req.model_id})",
            )

        if t == "script_generation":
            brief = str(inputs.get("brief") or p.get("brief", "")).strip()
            lang = str(p.get("language", "en")).strip().lower()
            script_text = (
                f"{brief}. El yapımı kalite ve zamansız tasarım ile hemen keşfedin."
                if lang == "tr"
                else f"Discover {brief}. Thoughtfully crafted for everyday moments."
            )
            if hasattr(self.planner, "plan"):
                try:
                    kwargs_s: dict[str, Any] = {"shot_count": 1}
                    if _supports_kwarg(self.planner.plan, "cancel_event"):
                        kwargs_s["cancel_event"] = cancel_event
                    pl = self.planner.plan(
                        f"Write ONE short spoken voiceover ad sentence in {'Turkish' if lang == 'tr' else 'English'} for: {brief}",
                        **kwargs_s,
                    )
                    if pl.shots and pl.shots[0].prompt:
                        # Keep deterministic clean copy when planner returns visual prompt words
                        candidate = pl.shots[0].title.strip()
                        if len(candidate.split()) >= 4:
                            script_text = candidate
                except AdapterCancelledError:
                    raise
                except Exception:
                    pass
            return {"script": script_text}, GraphNodeState(
                node_id=node.id,
                status=GraphNodeExecutionStatus.SUCCEEDED,
                summary=f"[{lang.upper()}] {script_text[:72]}",
            )

        if t == "text_to_speech":
            script = str(inputs.get("script") or p.get("text", "")).strip()
            rec = self.audio_service.synthesize_tts(
                script,
                voice_profile_id=p.get("voice_profile_id"),
                model_id=p.get("model_id"),
                language=p.get("language"),
                preset_voice=p.get("preset_voice"),
                character_id=p.get("character_id"),
                project_id=wf.project_id,
                normalize=bool(p.get("normalize", True)),
                target_sample_rate=int(p.get("target_sample_rate", 24000)),
                workflow_run_id=run.id,
                cancel_event=cancel_event,
            )
            return {"audio": rec["id"]}, GraphNodeState(
                node_id=node.id,
                status=GraphNodeExecutionStatus.SUCCEEDED,
                asset_id=rec["id"],
                summary=f"Audio {rec['id'][:8]} ({rec['model_id']}, {rec['duration_s']:.2f}s, {rec['sample_rate']}Hz, RTF {rec['rtf']:.2f})",
            )

        if t == "dialogue_generation":
            import json as _json

            raw_script = str(inputs.get("script") or p.get("script", "")).strip()
            segs = _json.loads(raw_script) if raw_script.startswith("[") else [
                {"speaker": "Speaker A", "voice_profile_id": p.get("voice_profile_id", "voice-kokoro-heart-en"), "text": raw_script}
            ]
            out = self.audio_service.synthesize_dialogue(
                segs,
                pause_s=float(p.get("pause_s", 0.30)),
                normalize=bool(p.get("normalize", True)),
                target_sample_rate=int(p.get("target_sample_rate", 24000)),
                project_id=wf.project_id,
                workflow_run_id=run.id,
                cancel_event=cancel_event,
            )
            aid = out["assembled"]["id"]
            return {"audio": aid, "segments": out["segment_ids"]}, GraphNodeState(
                node_id=node.id,
                status=GraphNodeExecutionStatus.SUCCEEDED,
                asset_id=aid,
                summary=f"Dialogue {aid[:8]} ({len(out['segment_ids'])} segs, {out['assembled']['duration_s']:.2f}s)",
            )

        if t == "audio_concatenate":
            seg_ids = list(inputs["segments"])
            rec = self.audio_service.concatenate_assets(
                seg_ids,
                pause_s=float(p.get("pause_s", 0.25)),
                target_sample_rate=int(p.get("target_sample_rate", 24000)),
                project_id=wf.project_id,
                workflow_run_id=run.id,
            )
            return {"audio": rec["id"]}, GraphNodeState(
                node_id=node.id,
                status=GraphNodeExecutionStatus.SUCCEEDED,
                asset_id=rec["id"],
                summary=f"Concat {rec['id'][:8]} ({len(seg_ids)} segs, {rec['duration_s']:.2f}s)",
            )

        if t == "audio_normalize":
            aid = str(inputs["audio"])
            rec = self.audio_service.normalize_asset(
                aid,
                target_lufs=float(p.get("target_lufs", -16.0)),
                target_sample_rate=int(p.get("target_sample_rate", 24000)),
                workflow_run_id=run.id,
            )
            return {"audio": rec["id"]}, GraphNodeState(
                node_id=node.id,
                status=GraphNodeExecutionStatus.SUCCEEDED,
                asset_id=rec["id"],
                summary=f"Normalized {rec['id'][:8]} ({rec['sample_rate']}Hz, {rec['duration_s']:.2f}s)",
            )

        if t == "audio_export":
            aid = str(inputs["audio"])
            exp = self.audio_service.export_asset(
                aid,
                fmt=str(p.get("format", "mp3")),
                mode=str(p.get("mode", "internal")),
            )
            return {"audio": aid}, GraphNodeState(
                node_id=node.id,
                status=GraphNodeExecutionStatus.SUCCEEDED,
                asset_id=aid,
                summary=f"Exported {exp['format'].upper()} ({exp['byte_size']} B, {exp['duration_s']:.2f}s)",
            )

        if t == "ugc_aesthetic_review":
            asset_id = str(inputs["image"])
            asset = self.repo.get_asset(asset_id)
            if asset is None:
                raise RuntimeError(f"Asset '{asset_id}' not found")
            img_path = safe_resolve(self.scheduler.settings.assets_dir, asset.relative_path)
            min_rating = max(1, min(int(p.get("min_rating", 3)), 5))
            with self.scheduler.acquire_heavy_slot(cancel_event, owner=f"photoagent:{asset_id[:8]}"):
                ev = self.photoagent.evaluate_image(
                    img_path,
                    asset_id=asset.id,
                    cancel_event=cancel_event,
                )
            rating = ev.parsed_rating
            passed = rating is not None and rating >= min_rating
            review_payload = {
                "verdict": "pass" if passed else ("retry" if rating is not None else "manual"),
                "issues": [] if passed else [f"aesthetic_rating={rating} < {min_rating}" if rating is not None else f"parse_status={ev.parsing_status}"],
                "reviewer_model": PHOTOAGENT_MODEL_ID,
                "photoagent": ev.to_dict(),
            }
            return (
                {"image": asset.id, "review": review_payload, "rating_passed": passed},
                GraphNodeState(
                    node_id=node.id,
                    status=GraphNodeExecutionStatus.SUCCEEDED,
                    asset_id=asset.id,
                    summary=f"PhotoAgent rating: {rating}/5 ({ev.parsing_status}, {ev.duration_ms}ms)",
                ),
            )

        if t == "image_upscale":
            import hashlib
            from studio.adapters.seedvr2 import read_png_dimensions
            from studio.domain.models import Asset, new_id

            asset_id = str(inputs["image"])
            src = self.repo.get_asset(asset_id)
            if src is None:
                raise RuntimeError(f"Source asset '{asset_id}' not found")
            src_path = safe_resolve(self.scheduler.settings.assets_dir, src.relative_path)
            res = int(p.get("resolution", 1024))
            softness = float(p.get("softness", 0.0))
            seed = int(p.get("seed", 42))
            quantize = int(p.get("quantize", 4)) if p.get("quantize") is not None else None
            low_ram = bool(p.get("low_ram", True))

            new_asset_id = new_id()
            rel_out = f"enhanced/{new_asset_id}.png"
            out_path = safe_resolve(self.scheduler.settings.assets_dir, rel_out)

            with self.scheduler.acquire_heavy_slot(cancel_event, owner=f"seedvr2:{src.id[:8]}"):
                up = self.seedvr2.upscale_image(
                    src_path,
                    out_path,
                    resolution=res,
                    softness=softness,
                    seed=seed,
                    quantize=quantize,
                    low_ram=low_ram,
                    cancel_event=cancel_event,
                )

            out_w, out_h = read_png_dimensions(out_path)
            raw_bytes = out_path.read_bytes()
            sha = hashlib.sha256(raw_bytes).hexdigest()

            enhanced = Asset(
                id=new_asset_id,
                project_id=wf.project_id or src.project_id,
                character_id=src.character_id,
                job_id=src.job_id,
                parent_ids=[src.id],
                relative_path=rel_out,
                sha256=sha,
                byte_size=len(raw_bytes),
                width=out_w,
                height=out_h,
                prompt=src.prompt,
                negative_prompt=src.negative_prompt,
                seed=seed,
                model_id=SEEDVR2_MODEL_ID,
                model_revision=SEEDVR2_REVISION,
                params={
                    "parent_asset_id": src.id,
                    "source_size": [src.width, src.height],
                    "resolution": res,
                    "softness": softness,
                    "quantize": quantize,
                    "low_ram": low_ram,
                    "duration_ms": up.duration_ms,
                },
                synthetic_label=src.synthetic_label,
                commercial_status=src.commercial_status,
                approved=False,
            )
            self.repo.create_asset(enhanced)
            return (
                {"image": enhanced.id},
                GraphNodeState(
                    node_id=node.id,
                    status=GraphNodeExecutionStatus.SUCCEEDED,
                    asset_id=enhanced.id,
                    summary=f"Upscaled {src.width}x{src.height} -> {out_w}x{out_h} ({up.duration_ms}ms)",
                ),
            )

        if t == "visual_quality_review":
            asset_id = str(inputs["image"])
            asset = self.repo.get_asset(asset_id)
            if asset is None:
                raise RuntimeError(f"Asset '{asset_id}' not found")
            prompt = str(inputs.get("prompt") or asset.prompt)
            char = inputs.get("character")
            shot = ShotSpec(index=1, title=node.label, composition="graph", lighting="graph", prompt=prompt)
            kwargs = {"character": char}
            if _supports_kwarg(self.reviewer.evaluate, "cancel_event"):
                kwargs["cancel_event"] = cancel_event
            if (
                char is not None
                and char.reference_asset_ids
                and _supports_kwarg(self.reviewer.evaluate, "reference_image_paths")
            ):
                refs = []
                for rid in char.reference_asset_ids[:2]:
                    ra = self.repo.get_asset(rid)
                    if ra:
                        refs.append(safe_resolve(self.scheduler.settings.assets_dir, ra.relative_path))
                kwargs["reference_image_paths"] = refs
            try:
                review = self.reviewer.evaluate(prompt, shot, asset, **kwargs)
            except AdapterCancelledError:
                raise
            except Exception as exc:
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
            passed = review.verdict == ReviewVerdict.PASS
            return (
                {"review": review.model_dump(mode="json"), "passed": passed},
                GraphNodeState(
                    node_id=node.id,
                    status=GraphNodeExecutionStatus.SUCCEEDED,
                    asset_id=asset.id,
                    summary=f"Verdict: {review.verdict.value} ({review.reviewer_model})",
                ),
            )

        if t == "prompt_revision":
            prompt = str(inputs.get("prompt") or p.get("prompt", "")).strip()
            rev_raw = inputs.get("review")
            review = (
                Review.model_validate(rev_raw)
                if isinstance(rev_raw, dict)
                else Review(asset_id="none", verdict=ReviewVerdict.RETRY, reviewer_model="manual")
            )
            shot = ShotSpec(index=1, title=node.label, composition="graph", lighting="graph", prompt=prompt)
            kwargs = {}
            if _supports_kwarg(self.planner.revise_prompt, "cancel_event"):
                kwargs["cancel_event"] = cancel_event
            revised = self.planner.revise_prompt(shot, review, int(p.get("attempt", 1)), **kwargs)
            return {"prompt": revised}, GraphNodeState(
                node_id=node.id, status=GraphNodeExecutionStatus.SUCCEEDED, summary=revised[:80]
            )

        if t == "conditional":
            cond_val: bool
            if "condition" in inputs:
                cond_val = bool(inputs["condition"])
            elif isinstance(inputs.get("review"), dict):
                field = str(p.get("field", "verdict"))
                expected = str(p.get("equals", "pass"))
                cond_val = str(inputs["review"].get(field, "")) == expected
            else:
                cond_val = bool(p.get("default", False))
            if cond_val:
                true_payload = inputs.get("image") if "image" in inputs else inputs.get("review", inputs.get("condition"))
                out_dict: dict[str, Any] = {"true": true_payload}
            else:
                false_payload = inputs.get("review") if "review" in inputs else inputs.get("condition")
                out_dict = {"false": false_payload}
            return out_dict, GraphNodeState(
                node_id=node.id,
                status=GraphNodeExecutionStatus.SUCCEEDED,
                summary=f"Branch -> {'true' if cond_val else 'false'}",
            )

        if t == "bounded_retry":
            prompt = str(inputs.get("prompt") or p.get("prompt", "")).strip()
            mr = max(0, min(int(p.get("max_retries", 2)), 3))
            return {"prompt": prompt}, GraphNodeState(
                node_id=node.id,
                status=GraphNodeExecutionStatus.SUCCEEDED,
                summary=f"Bounded retry guard (max {mr})",
            )

        if t == "human_approval":
            asset_id = str(inputs["image"])
            return {"image": asset_id}, GraphNodeState(
                node_id=node.id,
                status=GraphNodeExecutionStatus.AWAITING_HUMAN_APPROVAL,
                asset_id=asset_id,
                summary=f"Awaiting human approval for {asset_id[:8]}",
            )

        if t == "asset_output":
            raw_img = inputs["image"]
            if isinstance(raw_img, dict):
                asset_id = str(raw_img.get("asset_id") or "")
            else:
                asset_id = str(raw_img)
            if not asset_id or self.repo.get_asset(asset_id) is None:
                raise RuntimeError(f"asset_output received invalid asset payload: {raw_img!r}")
            return {"image": asset_id}, GraphNodeState(
                node_id=node.id,
                status=GraphNodeExecutionStatus.SUCCEEDED,
                asset_id=asset_id,
                summary=f"Output asset {asset_id[:8]}",
            )

        raise RuntimeError(f"Unsupported node type '{t}'")
