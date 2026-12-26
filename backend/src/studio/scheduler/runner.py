"""Single-worker scheduler, admission checks, and SSE event hub."""

from __future__ import annotations

import asyncio
import shutil
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from studio.adapters.base import AdapterCancelledError, AdapterError, ImageAdapter
from studio.adapters.routing import get_route
from studio.config import Settings
from studio.domain.models import (
    Asset,
    CommercialStatus,
    GenerationRequest,
    Job,
    JobStatus,
    new_id,
)
from studio.storage.assets import make_asset_relative_path, safe_resolve, sha256_file
from studio.storage.repository import Repository


class AdmissionError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class EventHub:
    """In-memory pub/sub for SSE event streaming."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subscribers: list[tuple[asyncio.AbstractEventLoop, asyncio.Queue[dict[str, Any]]]] = []

    def subscribe(self) -> tuple[asyncio.AbstractEventLoop, asyncio.Queue[dict[str, Any]]]:
        loop = asyncio.get_running_loop()
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=200)
        with self._lock:
            self._subscribers.append((loop, q))
        return loop, q

    def unsubscribe(self, entry: tuple[asyncio.AbstractEventLoop, asyncio.Queue[dict[str, Any]]]) -> None:
        with self._lock:
            if entry in self._subscribers:
                self._subscribers.remove(entry)

    def publish(self, event_type: str, payload: dict[str, Any]) -> None:
        event = {"type": event_type, "data": payload}
        with self._lock:
            subs = list(self._subscribers)
        for loop, q in subs:
            if not loop.is_closed():
                loop.call_soon_threadsafe(_safe_put, q, event)


def _safe_put(q: asyncio.Queue[dict[str, Any]], item: dict[str, Any]) -> None:
    if q.full():
        try:
            q.get_nowait()
        except asyncio.QueueEmpty:
            pass
    q.put_nowait(item)


def free_disk_gb(path: Path) -> float:
    path.mkdir(parents=True, exist_ok=True)
    return shutil.disk_usage(path).free / (1024**3)


class Scheduler:
    """Runs at most ONE heavy inference worker at a time."""

    def __init__(
        self,
        settings: Settings,
        repo: Repository,
        adapter: ImageAdapter,
        events: EventHub,
    ) -> None:
        self.settings = settings
        self.repo = repo
        self.adapter = adapter
        self.events = events

        self._wakeup = threading.Event()
        self._stop = threading.Event()
        self._cancel_lock = threading.Lock()
        # Global resource lock shared across ALL heavy inference runtimes (mflux, mlx-lm, mlx-vlm).
        self._heavy_lock = threading.Lock()
        self._active_owner: str | None = None
        self._active_job_id: str | None = None
        self._active_cancel: threading.Event | None = None
        self._thread: threading.Thread | None = None

    @property
    def active_owner(self) -> str | None:
        return self._active_owner

    @contextmanager
    def acquire_heavy_slot(
        self,
        cancel_event: threading.Event | None = None,
        *,
        owner: str = "external-mlx",
    ) -> Iterator[None]:
        """Acquire the single global heavy inference slot, honouring cancellation."""
        while True:
            if cancel_event and cancel_event.is_set():
                raise AdapterCancelledError("Cancelled while waiting for global resource slot")
            if self._heavy_lock.acquire(timeout=0.1):
                self._active_owner = owner
                break
        try:
            yield
        finally:
            self._active_owner = None
            self._heavy_lock.release()

    def start(self) -> int:
        recovered = self.repo.recover_interrupted_jobs()
        self._stop.clear()
        self._thread = threading.Thread(target=self._run_loop, name="studio-worker", daemon=True)
        self._thread.start()
        if recovered:
            self.events.publish("jobs_recovered", {"interrupted_count": recovered})
        return recovered

    def stop(self) -> None:
        self._stop.set()
        self._wakeup.set()
        with self._cancel_lock:
            if self._active_cancel:
                self._active_cancel.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5)
        self.adapter.unload()

    def check_admission(self, request: GenerationRequest) -> None:
        model = self.repo.get_model(request.model_id)
        if model is None:
            raise AdmissionError("MODEL_UNAVAILABLE", f"Model '{request.model_id}' not found.")
        needs_edit = bool(request.source_asset_id or request.reference_asset_ids)
        required_cap = "image-edit" if needs_edit else "text-to-image"
        if required_cap not in model.capabilities:
            raise AdmissionError(
                "UNSUPPORTED_CAPABILITY",
                f"Model '{model.id}' does not support {required_cap}.",
            )
        route = get_route(model.architecture)
        if route is None:
            raise AdmissionError(
                "UNSUPPORTED_ARCHITECTURE",
                f"Architecture '{model.architecture}' for model '{model.id}' is not supported or verified.",
            )
        if request.width > route.max_width or request.height > route.max_height:
            raise AdmissionError(
                "CONSTRAINT_EXCEEDED",
                f"Resolution {request.width}x{request.height} exceeds safe limit "
                f"{route.max_width}x{route.max_height} for '{model.id}'.",
            )
        if request.steps > route.max_steps:
            raise AdmissionError(
                "CONSTRAINT_EXCEEDED",
                f"steps={request.steps} exceeds safe limit {route.max_steps} for '{model.id}'.",
            )
        if needs_edit and not route.edit_executable:
            raise AdmissionError(
                "UNSUPPORTED_CAPABILITY",
                f"Model architecture '{model.architecture}' does not support image-edit.",
            )
        if request.source_asset_id and self.repo.get_asset(request.source_asset_id) is None:
            raise AdmissionError(
                "SOURCE_ASSET_NOT_FOUND",
                f"Source asset '{request.source_asset_id}' not found.",
            )
        for rid in request.reference_asset_ids:
            if self.repo.get_asset(rid) is None:
                raise AdmissionError(
                    "REFERENCE_ASSET_NOT_FOUND",
                    f"Reference asset '{rid}' not found.",
                )
        if request.lora_id:
            lora = self.repo.lora.get_lora(request.lora_id)
            if lora is None or lora["archived"]:
                raise AdmissionError(
                    "LORA_NOT_FOUND",
                    f"LoRA adapter '{request.lora_id}' not found or archived.",
                )
            ok_int, reason_int = self.repo.lora.verify_lora_integrity(request.lora_id)
            if not ok_int:
                raise AdmissionError("LORA_INTEGRITY_FAILED", reason_int)
            if lora["base_architecture"] != model.architecture:
                raise AdmissionError(
                    "LORA_INCOMPATIBLE",
                    f"LoRA '{lora['name']}' targets '{lora['base_architecture']}', not '{model.architecture}'.",
                )
            if not Path(lora["file_path"]).exists():
                raise AdmissionError(
                    "LORA_FILE_MISSING",
                    f"LoRA adapter file missing: {lora['file_path']}",
                )
        avail_gb = free_disk_gb(self.settings.assets_dir)
        if avail_gb < self.settings.min_free_disk_gb:
            raise AdmissionError(
                "DISK_FULL",
                f"Insufficient disk space: {avail_gb:.2f} GB free (min {self.settings.min_free_disk_gb:.2f} GB).",
            )

    def enqueue_generation(self, request: GenerationRequest) -> tuple[Job, bool]:
        self.check_admission(request)
        job = Job(
            idempotency_key=request.idempotency_key,
            workflow_run_id=request.workflow_run_id,
            kind="generate_image",
            status=JobStatus.QUEUED,
            request=request.model_dump(mode="json"),
        )
        stored, created = self.repo.create_job(job)
        if created:
            self.events.publish("job_updated", stored.model_dump(mode="json"))
            self._wakeup.set()
        return stored, created

    def cancel_job(self, job_id: str) -> Job | None:
        job = self.repo.get_job(job_id)
        if not job:
            return None
        if job.status == JobStatus.QUEUED:
            updated = self.repo.update_job_status(job_id, JobStatus.CANCELLED, error_code="CANCELLED")
            if updated:
                self.events.publish("job_updated", updated.model_dump(mode="json"))
            return updated
        with self._cancel_lock:
            if self._active_job_id == job_id and self._active_cancel is not None:
                self._active_cancel.set()
        return job

    def resume_job(self, job_id: str) -> Job | None:
        updated = self.repo.resume_job(job_id)
        if updated:
            self.events.publish("job_updated", updated.model_dump(mode="json"))
            self._wakeup.set()
        return updated

    def _run_loop(self) -> None:
        while not self._stop.is_set():
            job = self.repo.claim_next_queued_job()
            if job is None:
                self._wakeup.wait(timeout=0.5)
                self._wakeup.clear()
                continue
            self._execute_job(job)

    def _execute_job(self, job: Job) -> None:
        cancel_event = threading.Event()
        with self._cancel_lock:
            self._active_job_id = job.id
            self._active_cancel = cancel_event

        self.events.publish("job_updated", job.model_dump(mode="json"))
        try:
            req = GenerationRequest.model_validate(job.request)
            model = self.repo.get_model(req.model_id)
            if model is None:
                raise AdapterError("MODEL_UNAVAILABLE", f"Model '{req.model_id}' not found.")

            asset_id = new_id()
            rel_path = make_asset_relative_path(asset_id, ".png")
            out_path = safe_resolve(self.settings.assets_dir, rel_path)

            def on_progress(value: float | None) -> None:
                updated = self.repo.update_job_status(job.id, JobStatus.RUNNING, progress=value)
                if updated:
                    self.events.publish("job_updated", updated.model_dump(mode="json"))

            source_path: Path | None = None
            reference_paths: list[Path] = []
            parent_ids: list[str] = []
            inherited_status = model.commercial_status
            if req.source_asset_id:
                src_asset = self.repo.get_asset(req.source_asset_id)
                if src_asset is None:
                    raise AdapterError("SOURCE_ASSET_NOT_FOUND", f"Source asset '{req.source_asset_id}' not found.")
                source_path = safe_resolve(self.settings.assets_dir, src_asset.relative_path)
                parent_ids.append(src_asset.id)
                if src_asset.commercial_status != CommercialStatus.ALLOWED:
                    inherited_status = src_asset.commercial_status
            for rid in req.reference_asset_ids:
                ref_asset = self.repo.get_asset(rid)
                if ref_asset is None:
                    raise AdapterError("REFERENCE_ASSET_NOT_FOUND", f"Reference asset '{rid}' not found.")
                reference_paths.append(safe_resolve(self.settings.assets_dir, ref_asset.relative_path))
                if ref_asset.id not in parent_ids:
                    parent_ids.append(ref_asset.id)
                if ref_asset.commercial_status != CommercialStatus.ALLOWED:
                    inherited_status = ref_asset.commercial_status

            lora_paths: list[Path] = []
            lora_scales: list[float] = []
            lora_meta: dict[str, Any] | None = None
            if req.lora_id:
                lora = self.repo.lora.get_lora(req.lora_id)
                if lora is None or lora["archived"]:
                    raise AdapterError("LORA_NOT_FOUND", f"LoRA adapter '{req.lora_id}' not found or archived.")
                lp = Path(lora["file_path"])
                if not lp.exists():
                    raise AdapterError("LORA_FILE_MISSING", f"LoRA adapter file missing: {lp}")
                lora_paths.append(lp)
                lora_scales.append(float(req.lora_scale))
                lora_meta = {
                    "id": lora["id"],
                    "name": lora["name"],
                    "version": lora["version"],
                    "sha256": lora["sha256"],
                    "scale": float(req.lora_scale),
                }
                if not lora["commercial_allowed"]:
                    inherited_status = CommercialStatus.RESTRICTED

            with self.acquire_heavy_slot(cancel_event, owner=f"job:{job.id[:8]}"):
                self.adapter.load(model)
                result = self.adapter.generate(
                    model,
                    req,
                    out_path,
                    source_image_path=source_path,
                    reference_image_paths=reference_paths or None,
                    lora_paths=lora_paths or None,
                    lora_scales=lora_scales or None,
                    progress_cb=on_progress,
                    cancel_event=cancel_event,
                    timeout_s=self.settings.max_job_timeout_s,
                )

            params = dict(result.params)
            if req.reference_asset_ids:
                params["reference_asset_ids"] = list(req.reference_asset_ids)
            if lora_meta:
                params["lora"] = lora_meta

            asset = Asset(
                id=asset_id,
                project_id=req.project_id,
                character_id=req.character_id,
                job_id=job.id,
                parent_ids=parent_ids,
                relative_path=rel_path,
                sha256=sha256_file(result.output_path),
                byte_size=result.output_path.stat().st_size,
                width=result.width,
                height=result.height,
                prompt=req.prompt,
                negative_prompt=req.negative_prompt,
                seed=req.seed,
                model_id=model.id,
                model_revision=model.revision,
                params=params,
                synthetic_label=True,
                commercial_status=inherited_status,
                approved=False,
            )
            self.repo.create_asset(asset)
            done = self.repo.update_job_status(
                job.id,
                JobStatus.SUCCEEDED,
                progress=1.0,
                asset_id=asset.id,
            )
            # Connect completed generation jobs back to campaign_items automatically
            camp_id = (job.request or {}).get("campaign_id")
            item_id = (job.request or {}).get("campaign_item_id")
            if camp_id and item_id:
                self.repo.campaigns.update_item(
                    item_id,
                    {
                        "asset_id": asset.id,
                        "commercial_allowed": asset.commercial_status == CommercialStatus.ALLOWED,
                        "qa_status": "pending",
                    },
                )
                camp = self.repo.campaigns.get_campaign(camp_id)
                if camp:
                    imgs = [
                        i for i in camp["items"]
                        if i["kind"] in ("image", "enhanced_image") and i["asset_id"]
                    ]
                    if len(imgs) >= camp["scene_count"]:
                        self.repo.campaigns.update_campaign(
                            camp_id,
                            {"current_stage": "qa_review", "status": "awaiting_human_review"},
                        )
            self.events.publish("asset_created", asset.model_dump(mode="json"))
            if done:
                self.events.publish("job_updated", done.model_dump(mode="json"))
        except AdapterCancelledError:
            cancelled = self.repo.update_job_status(
                job.id,
                JobStatus.CANCELLED,
                error_code="CANCELLED",
                error_message="Job cancelled by user.",
            )
            if cancelled:
                self.events.publish("job_updated", cancelled.model_dump(mode="json"))
        except AdapterError as exc:
            failed = self.repo.update_job_status(
                job.id,
                JobStatus.FAILED,
                error_code=exc.code,
                error_message=exc.message,
            )
            if failed:
                self.events.publish("job_updated", failed.model_dump(mode="json"))
        except Exception as exc:
            failed = self.repo.update_job_status(
                job.id,
                JobStatus.FAILED,
                error_code="INTERNAL_ERROR",
                error_message=str(exc),
            )
            if failed:
                self.events.publish("job_updated", failed.model_dump(mode="json"))
        finally:
            with self._cancel_lock:
                self._active_job_id = None
                self._active_cancel = None
