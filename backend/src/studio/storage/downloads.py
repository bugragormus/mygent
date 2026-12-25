"""Revision-pinned Hugging Face model download manager with SHA-256 verification."""

from __future__ import annotations

import hashlib
import threading
from pathlib import Path
from typing import Callable

from studio.adapters.routing import resolve_cached_snapshot
from studio.domain.models import ModelDownloadJob, ModelDownloadStatus, ModelRecord
from studio.scheduler.runner import free_disk_gb
from studio.storage.repository import Repository


class DownloadAdmissionError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def compute_snapshot_checksum(snapshot_dir: Path) -> str:
    """Compute a deterministic SHA-256 manifest digest over all regular files in a snapshot."""
    digest = hashlib.sha256()
    files = sorted(p for p in snapshot_dir.rglob("*") if p.is_file())
    for path in files:
        rel = path.relative_to(snapshot_dir).as_posix()
        file_hash = hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                file_hash.update(chunk)
        digest.update(f"{rel}:{file_hash.hexdigest()}\n".encode("utf-8"))
    return digest.hexdigest()


class ModelDownloadManager:
    """Manages revision-pinned model downloads with disk admission & integrity checks."""

    def __init__(
        self,
        repo: Repository,
        cache_dir: Path,
        *,
        safety_margin_gb: float = 2.0,
        on_event: Callable[[str, dict], None] | None = None,
    ) -> None:
        self.repo = repo
        self.cache_dir = cache_dir
        self.safety_margin_gb = safety_margin_gb
        self.on_event = on_event
        self._lock = threading.Lock()
        self._active: dict[str, threading.Event] = {}

    def _emit(self, dl: ModelDownloadJob) -> None:
        if self.on_event:
            self.on_event("model_download_updated", dl.model_dump(mode="json"))

    def start_download(self, model: ModelRecord) -> ModelDownloadJob:
        if not model.revision or model.revision == "unpinned":
            raise DownloadAdmissionError(
                "UNPINNED_REVISION",
                f"Model '{model.id}' does not have a pinned revision SHA; download refused.",
            )
        # If already cached locally at the exact pinned revision, verify integrity immediately.
        existing_snap = resolve_cached_snapshot(model.repo, model.revision)
        needed_gb = (model.disk_bytes / (1024**3)) + self.safety_margin_gb
        if existing_snap is None:
            avail_gb = free_disk_gb(self.cache_dir)
            if avail_gb < needed_gb:
                raise DownloadAdmissionError(
                    "DISK_FULL",
                    f"Need {needed_gb:.2f} GB free for '{model.id}', only {avail_gb:.2f} GB available.",
                )

        with self._lock:
            if model.id in self._active:
                raise DownloadAdmissionError(
                    "DOWNLOAD_ACTIVE",
                    f"A download for '{model.id}' is already in progress.",
                )
            cancel_evt = threading.Event()
            self._active[model.id] = cancel_evt

        dl = self.repo.create_model_download(
            ModelDownloadJob(
                model_id=model.id,
                repo=model.repo,
                revision=model.revision,
                status=ModelDownloadStatus.QUEUED,
                total_bytes=model.disk_bytes,
            )
        )
        self._emit(dl)

        def _worker() -> None:
            try:
                updated = self.repo.update_model_download(
                    dl.id,
                    status=ModelDownloadStatus.DOWNLOADING,
                    progress=0.05 if existing_snap is None else 0.7,
                )
                if updated:
                    self._emit(updated)

                if cancel_evt.is_set():
                    cancelled = self.repo.update_model_download(
                        dl.id,
                        status=ModelDownloadStatus.CANCELLED,
                        error_code="CANCELLED",
                        error_message="Download cancelled by user.",
                    )
                    if cancelled:
                        self._emit(cancelled)
                    return

                snap_path = existing_snap
                if snap_path is None:
                    try:
                        from huggingface_hub import snapshot_download  # type: ignore[import-not-found]
                    except ImportError as exc:
                        raise RuntimeError(
                            "huggingface_hub is not installed in backend environment"
                        ) from exc
                    local_dir = snapshot_download(
                        repo_id=model.repo,
                        revision=model.revision,
                    )
                    snap_path = Path(local_dir)

                if cancel_evt.is_set():
                    cancelled = self.repo.update_model_download(
                        dl.id,
                        status=ModelDownloadStatus.CANCELLED,
                        error_code="CANCELLED",
                        error_message="Download cancelled before verification.",
                    )
                    if cancelled:
                        self._emit(cancelled)
                    return

                verifying = self.repo.update_model_download(
                    dl.id,
                    status=ModelDownloadStatus.VERIFYING,
                    progress=0.9,
                    local_path=str(snap_path),
                )
                if verifying:
                    self._emit(verifying)

                checksum = compute_snapshot_checksum(snap_path)
                self.repo.update_model_integrity(
                    model.id, local_path=str(snap_path), checksum=checksum
                )
                done = self.repo.update_model_download(
                    dl.id,
                    status=ModelDownloadStatus.SUCCEEDED,
                    progress=1.0,
                    bytes_downloaded=model.disk_bytes,
                    checksum=checksum,
                    local_path=str(snap_path),
                )
                if done:
                    self._emit(done)
            except Exception as exc:
                failed = self.repo.update_model_download(
                    dl.id,
                    status=ModelDownloadStatus.FAILED,
                    error_code="DOWNLOAD_FAILED",
                    error_message=str(exc),
                )
                if failed:
                    self._emit(failed)
            finally:
                with self._lock:
                    self._active.pop(model.id, None)

        threading.Thread(
            target=_worker, name=f"dl-{model.id[:12]}", daemon=True
        ).start()
        return dl

    def cancel_download(self, download_id: str) -> ModelDownloadJob | None:
        dl = self.repo.get_model_download(download_id)
        if not dl:
            return None
        with self._lock:
            evt = self._active.get(dl.model_id)
            if evt is not None:
                evt.set()
        if dl.status in {ModelDownloadStatus.QUEUED, ModelDownloadStatus.DOWNLOADING, ModelDownloadStatus.VERIFYING}:
            updated = self.repo.update_model_download(
                download_id,
                status=ModelDownloadStatus.CANCELLED,
                error_code="CANCELLED",
                error_message="Download cancelled by user.",
            )
            if updated:
                self._emit(updated)
            return updated
        return dl

    def resume_download(self, download_id: str) -> ModelDownloadJob | None:
        dl = self.repo.get_model_download(download_id)
        if not dl:
            return None
        if dl.status not in {ModelDownloadStatus.FAILED, ModelDownloadStatus.CANCELLED}:
            raise DownloadAdmissionError(
                "INVALID_STATE",
                f"Download in status '{dl.status.value}' cannot be resumed.",
            )
        model = self.repo.get_model(dl.model_id)
        if not model:
            raise DownloadAdmissionError("MODEL_NOT_FOUND", f"Model '{dl.model_id}' not found.")
        return self.start_download(model)
