"""SQLite repository with explicit transactions and restart recovery."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

from studio.domain.models import (
    Approval,
    Asset,
    Character,
    CommercialStatus,
    Job,
    JobStatus,
    ModelDownloadJob,
    ModelDownloadStatus,
    ModelRecord,
    Review,
    ReviewVerdict,
    ValidationStatus,
    WorkflowRun,
)
from studio.storage.agents_store import AgentStore
from studio.storage.audio_store import AudioStore
from studio.storage.db import connect, migrate
from studio.storage.campaigns_store import CampaignStore
from studio.storage.graphs_store import GraphStore
from studio.storage.lora_dataset_store import LoraDatasetStore
from studio.storage.products_store import ProductStore
from studio.storage.projects_store import ProjectStore
from studio.storage.video_store import VideoStore


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt is not None else None


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def default_model_registry() -> list[ModelRecord]:
    return [
        ModelRecord(
            id="z-image-turbo-q4",
            repo="mflux-community/z-image-turbo-mflux-q4",
            revision="f427e257d8e6ffa03edd4d9ac554a05809da456c",
            runtime="mflux",
            architecture="s3-dit-z-image-turbo",
            capabilities=["text-to-image"],
            quantization="q4",
            disk_bytes=int(5.50 * 1024**3),
            measured_peak_memory_mb=2869.8,
            license="Apache-2.0",
            commercial_status=CommercialStatus.ALLOWED,
            validation_status=ValidationStatus.VALIDATED,
        ),
        ModelRecord(
            id="z-image-turbo-q6",
            repo="mflux-community/z-image-turbo-mflux-q6",
            revision="d7afd5957de989f71b51108a70cb764ad2c2166c",
            runtime="mflux",
            architecture="s3-dit-z-image-turbo",
            capabilities=["text-to-image"],
            quantization="q6",
            disk_bytes=int(7.87 * 1024**3),
            license="Apache-2.0",
            commercial_status=CommercialStatus.ALLOWED,
            validation_status=ValidationStatus.UNVERIFIED,
        ),
        ModelRecord(
            id="flux2-klein-4b-q4",
            repo="mflux-community/flux2-klein-4b-mflux-q4",
            revision="794cd159538149ad9830848508c31f0ea7088e58",
            runtime="mflux",
            architecture="flux2-klein-4b",
            capabilities=["text-to-image", "image-edit"],
            quantization="q4",
            disk_bytes=int(4.30 * 1024**3),
            measured_peak_memory_mb=5816.3,
            license="Apache-2.0",
            commercial_status=CommercialStatus.ALLOWED,
            validation_status=ValidationStatus.VALIDATED,
        ),
        ModelRecord(
            id="qwen3-4b-4bit",
            repo="mlx-community/Qwen3-4B-4bit",
            revision="4dcb3d101c2a062e5c1d4bb173588c54ea6c4d25",
            runtime="mlx-lm",
            architecture="qwen3-4b-instruct",
            capabilities=["planning"],
            quantization="q4",
            disk_bytes=int(2.12 * 1024**3),
            measured_peak_memory_mb=2613.2,
            license="Apache-2.0",
            commercial_status=CommercialStatus.ALLOWED,
            validation_status=ValidationStatus.VALIDATED,
        ),
        ModelRecord(
            id="qwen2.5-vl-7b-4bit",
            repo="mlx-community/Qwen2.5-VL-7B-Instruct-4bit",
            revision="fdcc572e8b05ba9daeaf71be8c9e4267c826ff9b",
            runtime="mlx-vlm",
            architecture="qwen2.5-vl-7b",
            capabilities=["vision-review"],
            quantization="q4",
            disk_bytes=int(5.27 * 1024**3),
            measured_peak_memory_mb=5400.0,
            license="Apache-2.0",
            commercial_status=CommercialStatus.ALLOWED,
            validation_status=ValidationStatus.VALIDATED,
        ),
        ModelRecord(
            id="qwen3-8b-4bit",
            repo="mlx-community/Qwen3-8B-4bit",
            revision="545dc4251c05440727734bcd94334791f6ab0192",
            runtime="mlx-lm",
            architecture="qwen3-8b-instruct",
            capabilities=["planning"],
            quantization="q4",
            disk_bytes=4623784971,
            license="Apache-2.0",
            commercial_status=CommercialStatus.ALLOWED,
            validation_status=ValidationStatus.VALIDATED,
        ),
        ModelRecord(
            id="chatr-omni-2.1-mlx-4bit",
            repo="VisualInference/ChatR-Omni-Image-2.1-Uncensored-MLX-4bit",
            revision="2f02ad877d551717c1e203d62e386ccf58ea6c2e",
            runtime="mflux",
            architecture="qwen-image-2.1-omni",
            capabilities=["text-to-image", "image-edit"],
            quantization="q4",
            disk_bytes=10639732228,
            license="qwen-research",
            commercial_status=CommercialStatus.RESTRICTED,
            validation_status=ValidationStatus.EXPERIMENTAL,
        ),
        ModelRecord(
            id="photoagent-ugc-reward-7b-gguf",
            repo="prithivMLmods/PhotoAgent-UGC-Reward-7B-GGUF",
            revision="d62a7a64fd3b50e3f21c05d04d3bb9f68db44180",
            runtime="llama-cpp-mtmd",
            architecture="qwen2.5-vl-reward-gguf",
            capabilities=["aesthetic-rating"],
            quantization="Q4_K_M + mmproj-q8_0",
            disk_bytes=5250000000,
            license="Apache-2.0",
            commercial_status=CommercialStatus.ALLOWED,
            validation_status=ValidationStatus.VALIDATED,
        ),
        ModelRecord(
            id="seedvr2-3b",
            repo="numz/SeedVR2_comfyUI",
            revision="local-verified",
            runtime="mflux",
            architecture="seedvr2-3b",
            capabilities=["upscale", "enhancement"],
            quantization="q4",
            disk_bytes=3200000000,
            license="Apache-2.0",
            commercial_status=CommercialStatus.ALLOWED,
            validation_status=ValidationStatus.VALIDATED,
        ),
        ModelRecord(
            id="kokoro-82m-bf16",
            repo="mlx-community/Kokoro-82M-bf16",
            revision="a71e4d38b236d968966a2002c4c895dbd12b1c3c",
            runtime="mlx-audio",
            architecture="kokoro-82m",
            capabilities=["tts", "audio"],
            quantization="bf16",
            disk_bytes=330000000,
            license="Apache-2.0",
            commercial_status=CommercialStatus.ALLOWED,
            validation_status=ValidationStatus.VALIDATED,
        ),
        ModelRecord(
            id="chatterbox-mtl-v3",
            repo="ResembleAI/chatterbox",
            revision="5bb1f6ee58e50c3b8d408bc82a6d3740c2db6e18",
            runtime="mlx-audio",
            architecture="chatterbox-multilingual-v3",
            capabilities=["tts", "audio", "multilingual", "voice-reference"],
            quantization="fp16",
            disk_bytes=3200000000,
            license="MIT",
            commercial_status=CommercialStatus.ALLOWED,
            validation_status=ValidationStatus.VALIDATED,
        ),
    ]


class Repository:
    def __init__(self, db_path: Path) -> None:
        self._lock = threading.RLock()
        self.conn = connect(db_path)
        self.schema_version = migrate(self.conn)
        self.seed_default_models()
        self.agents = AgentStore(self.conn, self._lock)
        self.projects = ProjectStore(self.conn, self._lock)
        self.graphs = GraphStore(self.conn, self._lock)
        self.audio = AudioStore(self.conn, self._lock)
        self.audio.seed_default_profiles()
        self.lora = LoraDatasetStore(self.conn, self._lock)
        self.video = VideoStore(self.conn, self._lock)
        self.products = ProductStore(self.conn, self._lock)
        self.campaigns = CampaignStore(self.conn, self._lock)

    def close(self) -> None:
        with self._lock:
            self.conn.close()

    def seed_default_models(self) -> None:
        with self._lock, self.conn:
            for m in default_model_registry():
                self.conn.execute(
                    """
                    INSERT OR IGNORE INTO models (
                        id, repo, revision, runtime, architecture, capabilities,
                        quantization, disk_bytes, measured_peak_memory_mb, license,
                        commercial_status, checksum, local_path, validation_status,
                        schema_version, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        m.id,
                        m.repo,
                        m.revision,
                        m.runtime,
                        m.architecture,
                        json.dumps(m.capabilities),
                        m.quantization,
                        m.disk_bytes,
                        m.measured_peak_memory_mb,
                        m.license,
                        m.commercial_status.value,
                        m.checksum,
                        m.local_path,
                        m.validation_status.value,
                        m.schema_version,
                        _iso(m.created_at),
                        _iso(m.updated_at),
                    ),
                )

    def _row_to_model(self, row: sqlite3.Row) -> ModelRecord:
        return ModelRecord(
            id=row["id"],
            repo=row["repo"],
            revision=row["revision"],
            runtime=row["runtime"],
            architecture=row["architecture"],
            capabilities=json.loads(row["capabilities"]),
            quantization=row["quantization"],
            disk_bytes=row["disk_bytes"],
            measured_peak_memory_mb=row["measured_peak_memory_mb"],
            license=row["license"],
            commercial_status=CommercialStatus(row["commercial_status"]),
            checksum=row["checksum"],
            local_path=row["local_path"],
            validation_status=ValidationStatus(row["validation_status"]),
            schema_version=row["schema_version"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    def list_models(self) -> list[ModelRecord]:
        with self._lock:
            rows = self.conn.execute("SELECT * FROM models ORDER BY id").fetchall()
            return [self._row_to_model(r) for r in rows]

    def get_model(self, model_id: str) -> ModelRecord | None:
        with self._lock:
            row = self.conn.execute(
                "SELECT * FROM models WHERE id = ?", (model_id,)
            ).fetchone()
            return self._row_to_model(row) if row else None

    def _row_to_job(self, row: sqlite3.Row) -> Job:
        return Job(
            id=row["id"],
            idempotency_key=row["idempotency_key"],
            workflow_run_id=row["workflow_run_id"],
            kind=row["kind"],
            status=JobStatus(row["status"]),
            request=json.loads(row["request"]),
            attempts=row["attempts"],
            progress=row["progress"],
            error_code=row["error_code"],
            error_message=row["error_message"],
            asset_id=row["asset_id"],
            heartbeat_at=(
                datetime.fromisoformat(row["heartbeat_at"])
                if row["heartbeat_at"]
                else None
            ),
            schema_version=row["schema_version"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    def create_job(self, job: Job) -> tuple[Job, bool]:
        """Insert a job; returns (existing_job, False) on idempotency key hit."""
        with self._lock, self.conn:
            if job.idempotency_key:
                existing = self.conn.execute(
                    "SELECT * FROM jobs WHERE idempotency_key = ?",
                    (job.idempotency_key,),
                ).fetchone()
                if existing:
                    return self._row_to_job(existing), False
            self.conn.execute(
                """
                INSERT INTO jobs (
                    id, idempotency_key, workflow_run_id, kind, status, request,
                    attempts, progress, error_code, error_message, asset_id,
                    heartbeat_at, schema_version, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job.id,
                    job.idempotency_key,
                    job.workflow_run_id,
                    job.kind,
                    job.status.value,
                    json.dumps(job.request),
                    job.attempts,
                    job.progress,
                    job.error_code,
                    job.error_message,
                    job.asset_id,
                    _iso(job.heartbeat_at),
                    job.schema_version,
                    _iso(job.created_at),
                    _iso(job.updated_at),
                ),
            )
            return job, True

    def get_job(self, job_id: str) -> Job | None:
        with self._lock:
            row = self.conn.execute(
                "SELECT * FROM jobs WHERE id = ?", (job_id,)
            ).fetchone()
            return self._row_to_job(row) if row else None

    def list_jobs(self, limit: int = 50) -> list[Job]:
        with self._lock:
            rows = self.conn.execute(
                "SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [self._row_to_job(r) for r in rows]

    def claim_next_queued_job(self) -> Job | None:
        with self._lock, self.conn:
            row = self.conn.execute(
                """
                SELECT * FROM jobs
                WHERE status = ?
                ORDER BY created_at ASC
                LIMIT 1
                """,
                (JobStatus.QUEUED.value,),
            ).fetchone()
            if not row:
                return None
            now = _now_iso()
            self.conn.execute(
                """
                UPDATE jobs
                SET status = ?, attempts = attempts + 1, heartbeat_at = ?, updated_at = ?
                WHERE id = ? AND status = ?
                """,
                (
                    JobStatus.RUNNING.value,
                    now,
                    now,
                    row["id"],
                    JobStatus.QUEUED.value,
                ),
            )
            updated = self.conn.execute(
                "SELECT * FROM jobs WHERE id = ?", (row["id"],)
            ).fetchone()
            return self._row_to_job(updated) if updated else None

    def update_job_status(
        self,
        job_id: str,
        status: JobStatus,
        *,
        progress: float | None = None,
        error_code: str | None = None,
        error_message: str | None = None,
        asset_id: str | None = None,
    ) -> Job | None:
        with self._lock, self.conn:
            now = _now_iso()
            self.conn.execute(
                """
                UPDATE jobs
                SET status = ?,
                    progress = COALESCE(?, progress),
                    error_code = ?,
                    error_message = ?,
                    asset_id = COALESCE(?, asset_id),
                    heartbeat_at = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    status.value,
                    progress,
                    error_code,
                    error_message,
                    asset_id,
                    now,
                    now,
                    job_id,
                ),
            )
            row = self.conn.execute(
                "SELECT * FROM jobs WHERE id = ?", (job_id,)
            ).fetchone()
            return self._row_to_job(row) if row else None

    def recover_interrupted_jobs(self) -> int:
        """Mark jobs and workflow_runs left in RUNNING/PLANNED state across restarts as INTERRUPTED."""
        now = _now_iso()
        with self._lock, self.conn:
            cur_jobs = self.conn.execute(
                """
                UPDATE jobs
                SET status = ?, error_code = 'RESTART_INTERRUPTED',
                    error_message = 'Job was running when backend stopped; explicit resume required.',
                    updated_at = ?
                WHERE status = ?
                """,
                (JobStatus.INTERRUPTED.value, now, JobStatus.RUNNING.value),
            )
            cur_wf = self.conn.execute(
                """
                UPDATE workflow_runs
                SET status = 'interrupted', updated_at = ?
                WHERE status IN ('running', 'planned')
                """,
                (now,),
            )
            cur_gr = self.conn.execute(
                """
                UPDATE graph_runs
                SET status = 'interrupted', finished_at = ?
                WHERE status = 'running'
                """,
                (now,),
            )
            return cur_jobs.rowcount + cur_wf.rowcount + cur_gr.rowcount

    def update_model_integrity(
        self,
        model_id: str,
        *,
        local_path: str | None,
        checksum: str | None,
    ) -> ModelRecord | None:
        with self._lock, self.conn:
            self.conn.execute(
                """
                UPDATE models
                SET local_path = COALESCE(?, local_path),
                    checksum = COALESCE(?, checksum),
                    updated_at = ?
                WHERE id = ?
                """,
                (local_path, checksum, _now_iso(), model_id),
            )
            row = self.conn.execute(
                "SELECT * FROM models WHERE id = ?", (model_id,)
            ).fetchone()
            return self._row_to_model(row) if row else None

    def _row_to_download(self, row: sqlite3.Row) -> ModelDownloadJob:
        return ModelDownloadJob(
            id=row["id"],
            model_id=row["model_id"],
            repo=row["repo"],
            revision=row["revision"],
            status=ModelDownloadStatus(row["status"]),
            progress=row["progress"],
            bytes_downloaded=row["bytes_downloaded"],
            total_bytes=row["total_bytes"],
            checksum=row["checksum"],
            local_path=row["local_path"],
            error_code=row["error_code"],
            error_message=row["error_message"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    def create_model_download(self, dl: ModelDownloadJob) -> ModelDownloadJob:
        with self._lock, self.conn:
            self.conn.execute(
                """
                INSERT INTO model_downloads (
                    id, model_id, repo, revision, status, progress,
                    bytes_downloaded, total_bytes, checksum, local_path,
                    error_code, error_message, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    dl.id,
                    dl.model_id,
                    dl.repo,
                    dl.revision,
                    dl.status.value,
                    dl.progress,
                    dl.bytes_downloaded,
                    dl.total_bytes,
                    dl.checksum,
                    dl.local_path,
                    dl.error_code,
                    dl.error_message,
                    _iso(dl.created_at),
                    _iso(dl.updated_at),
                ),
            )
            return dl

    def update_model_download(
        self,
        download_id: str,
        *,
        status: ModelDownloadStatus,
        progress: float | None = None,
        bytes_downloaded: int | None = None,
        total_bytes: int | None = None,
        checksum: str | None = None,
        local_path: str | None = None,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> ModelDownloadJob | None:
        with self._lock, self.conn:
            self.conn.execute(
                """
                UPDATE model_downloads
                SET status = ?,
                    progress = COALESCE(?, progress),
                    bytes_downloaded = COALESCE(?, bytes_downloaded),
                    total_bytes = COALESCE(?, total_bytes),
                    checksum = COALESCE(?, checksum),
                    local_path = COALESCE(?, local_path),
                    error_code = ?,
                    error_message = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    status.value,
                    progress,
                    bytes_downloaded,
                    total_bytes,
                    checksum,
                    local_path,
                    error_code,
                    error_message,
                    _now_iso(),
                    download_id,
                ),
            )
            row = self.conn.execute(
                "SELECT * FROM model_downloads WHERE id = ?", (download_id,)
            ).fetchone()
            return self._row_to_download(row) if row else None

    def get_model_download(self, download_id: str) -> ModelDownloadJob | None:
        with self._lock:
            row = self.conn.execute(
                "SELECT * FROM model_downloads WHERE id = ?", (download_id,)
            ).fetchone()
            return self._row_to_download(row) if row else None

    def list_model_downloads(self, limit: int = 50) -> list[ModelDownloadJob]:
        with self._lock:
            rows = self.conn.execute(
                "SELECT * FROM model_downloads ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [self._row_to_download(r) for r in rows]

    def resume_job(self, job_id: str) -> Job | None:
        with self._lock, self.conn:
            row = self.conn.execute(
                "SELECT * FROM jobs WHERE id = ?", (job_id,)
            ).fetchone()
            if not row:
                return None
            if JobStatus(row["status"]) not in {
                JobStatus.INTERRUPTED,
                JobStatus.FAILED,
                JobStatus.CANCELLED,
            }:
                raise ValueError(f"Job in status '{row['status']}' cannot be resumed")
            self.conn.execute(
                """
                UPDATE jobs
                SET status = ?, error_code = NULL, error_message = NULL,
                    progress = NULL, updated_at = ?
                WHERE id = ?
                """,
                (JobStatus.QUEUED.value, _now_iso(), job_id),
            )
            updated = self.conn.execute(
                "SELECT * FROM jobs WHERE id = ?", (job_id,)
            ).fetchone()
            return self._row_to_job(updated) if updated else None

    def _row_to_asset(self, row: sqlite3.Row) -> Asset:
        return Asset(
            id=row["id"],
            project_id=row["project_id"],
            character_id=row["character_id"],
            job_id=row["job_id"],
            parent_ids=json.loads(row["parent_ids"]),
            relative_path=row["relative_path"],
            sha256=row["sha256"],
            byte_size=row["byte_size"],
            width=row["width"],
            height=row["height"],
            prompt=row["prompt"],
            negative_prompt=row["negative_prompt"],
            seed=row["seed"],
            model_id=row["model_id"],
            model_revision=row["model_revision"],
            params=json.loads(row["params"]),
            synthetic_label=bool(row["synthetic_label"]),
            commercial_status=CommercialStatus(row["commercial_status"]),
            approved=bool(row["approved"]),
            schema_version=row["schema_version"],
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    def create_asset(self, asset: Asset) -> Asset:
        with self._lock, self.conn:
            self.conn.execute(
                """
                INSERT INTO assets (
                    id, project_id, character_id, job_id, parent_ids, relative_path,
                    sha256, byte_size, width, height, prompt, negative_prompt, seed,
                    model_id, model_revision, params, synthetic_label,
                    commercial_status, approved, schema_version, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    asset.id,
                    asset.project_id,
                    asset.character_id,
                    asset.job_id,
                    json.dumps(asset.parent_ids),
                    asset.relative_path,
                    asset.sha256,
                    asset.byte_size,
                    asset.width,
                    asset.height,
                    asset.prompt,
                    asset.negative_prompt,
                    asset.seed,
                    asset.model_id,
                    asset.model_revision,
                    json.dumps(asset.params),
                    int(asset.synthetic_label),
                    asset.commercial_status.value,
                    int(asset.approved),
                    asset.schema_version,
                    _iso(asset.created_at),
                ),
            )
            return asset

    def list_assets(self, limit: int = 100) -> list[Asset]:
        with self._lock:
            rows = self.conn.execute(
                "SELECT * FROM assets ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [self._row_to_asset(r) for r in rows]

    def get_asset(self, asset_id: str) -> Asset | None:
        with self._lock:
            row = self.conn.execute(
                "SELECT * FROM assets WHERE id = ?", (asset_id,)
            ).fetchone()
            return self._row_to_asset(row) if row else None

    def record_approval(self, approval: Approval) -> Approval:
        with self._lock, self.conn:
            self.conn.execute(
                """
                INSERT INTO approvals (
                    id, asset_id, approved, commercial_export_requested, note, decided_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    approval.id,
                    approval.asset_id,
                    int(approval.approved),
                    int(approval.commercial_export_requested),
                    approval.note,
                    _iso(approval.decided_at),
                ),
            )
            self.conn.execute(
                "UPDATE assets SET approved = ? WHERE id = ?",
                (int(approval.approved), approval.asset_id),
            )
            return approval

    def create_character(self, char: Character) -> Character:
        with self._lock, self.conn:
            self.conn.execute(
                """
                INSERT INTO characters (
                    id, name, is_synthetic, consent_note, appearance, style,
                    reference_asset_ids, lora_path, schema_version, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    char.id,
                    char.name,
                    int(char.is_synthetic),
                    char.consent_note,
                    char.appearance,
                    char.style,
                    json.dumps(char.reference_asset_ids),
                    char.lora_path,
                    char.schema_version,
                    _iso(char.created_at),
                    _iso(char.updated_at),
                ),
            )
            return char

    def list_characters(self) -> list[Character]:
        with self._lock:
            rows = self.conn.execute(
                "SELECT * FROM characters ORDER BY created_at DESC"
            ).fetchall()
            return [
                Character(
                    id=r["id"],
                    name=r["name"],
                    is_synthetic=bool(r["is_synthetic"]),
                    consent_note=r["consent_note"],
                    appearance=r["appearance"],
                    style=r["style"],
                    reference_asset_ids=json.loads(r["reference_asset_ids"]),
                    lora_path=r["lora_path"],
                    schema_version=r["schema_version"],
                    created_at=datetime.fromisoformat(r["created_at"]),
                    updated_at=datetime.fromisoformat(r["updated_at"]),
                )
                for r in rows
            ]

    def get_character(self, character_id: str) -> Character | None:
        with self._lock:
            r = self.conn.execute(
                "SELECT * FROM characters WHERE id = ?", (character_id,)
            ).fetchone()
            if not r:
                return None
            return Character(
                id=r["id"],
                name=r["name"],
                is_synthetic=bool(r["is_synthetic"]),
                consent_note=r["consent_note"],
                appearance=r["appearance"],
                style=r["style"],
                reference_asset_ids=json.loads(r["reference_asset_ids"]),
                lora_path=r["lora_path"],
                schema_version=r["schema_version"],
                created_at=datetime.fromisoformat(r["created_at"]),
                updated_at=datetime.fromisoformat(r["updated_at"]),
            )

    def _record_character_version(self, char: Character, note: str = "") -> None:
        row = self.conn.execute(
            "SELECT COALESCE(MAX(version), 0) AS v FROM character_versions WHERE character_id = ?",
            (char.id,),
        ).fetchone()
        next_v = int(row["v"]) + 1 if row else 1
        self.conn.execute(
            """
            INSERT INTO character_versions (
                id, character_id, version, name, appearance, style,
                reference_asset_ids, change_note, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                f"{char.id}-v{next_v}",
                char.id,
                next_v,
                char.name,
                char.appearance,
                char.style,
                json.dumps(char.reference_asset_ids),
                note,
                _now_iso(),
            ),
        )

    def update_character(
        self,
        character_id: str,
        updates: dict,
        *,
        change_note: str = "profile updated",
    ) -> Character | None:
        existing = self.get_character(character_id)
        if not existing:
            return None
        merged = existing.model_copy(update={k: v for k, v in updates.items() if v is not None})
        now = _now_iso()
        with self._lock, self.conn:
            self._record_character_version(existing, note=f"before: {change_note}")
            self.conn.execute(
                """
                UPDATE characters
                SET name=?, appearance=?, style=?, consent_note=?,
                    reference_asset_ids=?, lora_path=?, updated_at=?
                WHERE id=?
                """,
                (
                    merged.name,
                    merged.appearance,
                    merged.style,
                    merged.consent_note,
                    json.dumps(merged.reference_asset_ids),
                    merged.lora_path,
                    now,
                    character_id,
                ),
            )
        return self.get_character(character_id)

    def list_character_versions(self, character_id: str) -> list[dict]:
        with self._lock:
            rows = self.conn.execute(
                "SELECT * FROM character_versions WHERE character_id = ? ORDER BY version DESC",
                (character_id,),
            ).fetchall()
            return [
                {
                    "id": r["id"],
                    "character_id": r["character_id"],
                    "version": r["version"],
                    "name": r["name"],
                    "appearance": r["appearance"],
                    "style": r["style"],
                    "reference_asset_ids": json.loads(r["reference_asset_ids"]),
                    "change_note": r["change_note"],
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    def delete_character(self, character_id: str) -> bool:
        with self._lock, self.conn:
            cur = self.conn.execute("DELETE FROM characters WHERE id = ?", (character_id,))
            return cur.rowcount > 0

    def _row_to_workflow(self, row: sqlite3.Row) -> WorkflowRun:
        return WorkflowRun(
            id=row["id"],
            project_id=row["project_id"],
            character_id=row["character_id"],
            brief=row["brief"],
            status=row["status"],
            retry_count=row["retry_count"],
            max_retries=row["max_retries"],
            plan=json.loads(row["plan"]),
            schema_version=row["schema_version"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    def create_workflow_run(self, run: WorkflowRun) -> WorkflowRun:
        with self._lock, self.conn:
            self.conn.execute(
                """
                INSERT INTO workflow_runs (
                    id, project_id, character_id, brief, status, retry_count,
                    max_retries, plan, schema_version, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run.id,
                    run.project_id,
                    run.character_id,
                    run.brief,
                    run.status,
                    run.retry_count,
                    run.max_retries,
                    json.dumps(run.plan),
                    run.schema_version,
                    _iso(run.created_at),
                    _iso(run.updated_at),
                ),
            )
            return run

    def get_workflow_run(self, run_id: str) -> WorkflowRun | None:
        with self._lock:
            row = self.conn.execute(
                "SELECT * FROM workflow_runs WHERE id = ?", (run_id,)
            ).fetchone()
            return self._row_to_workflow(row) if row else None

    def list_workflow_runs(self, limit: int = 50) -> list[WorkflowRun]:
        with self._lock:
            rows = self.conn.execute(
                "SELECT * FROM workflow_runs ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [self._row_to_workflow(r) for r in rows]

    def update_workflow_plan(self, run_id: str, plan: dict) -> WorkflowRun | None:
        with self._lock, self.conn:
            self.conn.execute(
                "UPDATE workflow_runs SET plan = ?, updated_at = ? WHERE id = ?",
                (json.dumps(plan), _now_iso(), run_id),
            )
            row = self.conn.execute(
                "SELECT * FROM workflow_runs WHERE id = ?", (run_id,)
            ).fetchone()
            return self._row_to_workflow(row) if row else None

    def update_workflow_run(
        self, run_id: str, *, status: str, retry_count: int
    ) -> WorkflowRun | None:
        """Update workflow status, never allowing terminal 'cancelled' to revert."""
        with self._lock, self.conn:
            row = self.conn.execute(
                "SELECT * FROM workflow_runs WHERE id = ?", (run_id,)
            ).fetchone()
            if not row:
                return None
            if row["status"] == "cancelled" and status != "cancelled":
                return self._row_to_workflow(row)
            self.conn.execute(
                """
                UPDATE workflow_runs
                SET status = ?, retry_count = ?, updated_at = ?
                WHERE id = ?
                """,
                (status, retry_count, _now_iso(), run_id),
            )
            updated = self.conn.execute(
                "SELECT * FROM workflow_runs WHERE id = ?", (run_id,)
            ).fetchone()
            return self._row_to_workflow(updated) if updated else None

    def create_review(self, review: Review) -> Review:
        with self._lock, self.conn:
            self.conn.execute(
                """
                INSERT INTO reviews (
                    id, asset_id, verdict, issues, evidence, suggested_changes,
                    scores, reviewer_model, schema_version, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    review.id,
                    review.asset_id,
                    review.verdict.value,
                    json.dumps(review.issues),
                    json.dumps(review.evidence),
                    json.dumps(review.suggested_changes),
                    json.dumps(review.scores) if review.scores is not None else None,
                    review.reviewer_model,
                    review.schema_version,
                    _iso(review.created_at),
                ),
            )
            return review

    def list_reviews_for_asset(self, asset_id: str) -> list[Review]:
        with self._lock:
            rows = self.conn.execute(
                "SELECT * FROM reviews WHERE asset_id = ? ORDER BY created_at DESC",
                (asset_id,),
            ).fetchall()
            return [
                Review(
                    id=r["id"],
                    asset_id=r["asset_id"],
                    verdict=ReviewVerdict(r["verdict"]),
                    issues=json.loads(r["issues"]),
                    evidence=json.loads(r["evidence"]),
                    suggested_changes=json.loads(r["suggested_changes"]),
                    scores=json.loads(r["scores"]) if r["scores"] is not None else None,
                    reviewer_model=r["reviewer_model"],
                    schema_version=r["schema_version"],
                    created_at=datetime.fromisoformat(r["created_at"]),
                )
                for r in rows
            ]

    def delete_asset(self, asset_id: str) -> Asset | None:
        with self._lock, self.conn:
            row = self.conn.execute(
                "SELECT * FROM assets WHERE id = ?", (asset_id,)
            ).fetchone()
            if not row:
                return None
            asset = self._row_to_asset(row)
            self.conn.execute("DELETE FROM assets WHERE id = ?", (asset_id,))
            return asset

    def delete_workflow_run(self, run_id: str) -> bool:
        with self._lock, self.conn:
            cur = self.conn.execute(
                "DELETE FROM workflow_runs WHERE id = ?", (run_id,)
            )
            return cur.rowcount > 0

    def delete_job(self, job_id: str) -> bool:
        with self._lock, self.conn:
            cur = self.conn.execute(
                "DELETE FROM jobs WHERE id = ? AND status != ?",
                (job_id, JobStatus.RUNNING.value),
            )
            return cur.rowcount > 0
