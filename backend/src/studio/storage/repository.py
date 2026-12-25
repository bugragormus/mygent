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
    ModelRecord,
    Review,
    ReviewVerdict,
    ValidationStatus,
    WorkflowRun,
)
from studio.storage.db import connect, migrate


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
            id="chatr-omni-2.1-mlx-4bit",
            repo="VisualInference/ChatR-Omni-Image-2.1-Uncensored-MLX-4bit",
            revision="unpinned",
            runtime="mflux",
            architecture="qwen-image-2.1-omni",
            capabilities=["text-to-image", "image-edit"],
            quantization="q4",
            disk_bytes=int(10.6 * 1024**3),
            license="unverified",
            commercial_status=CommercialStatus.UNKNOWN,
            validation_status=ValidationStatus.EXPERIMENTAL,
        ),
    ]


class Repository:
    def __init__(self, db_path: Path) -> None:
        self._lock = threading.RLock()
        self.conn = connect(db_path)
        self.schema_version = migrate(self.conn)
        self.seed_default_models()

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
        """Mark jobs left in RUNNING state across restarts as INTERRUPTED."""
        with self._lock, self.conn:
            cur = self.conn.execute(
                """
                UPDATE jobs
                SET status = ?, error_code = 'RESTART_INTERRUPTED',
                    error_message = 'Job was running when backend stopped; explicit resume required.',
                    updated_at = ?
                WHERE status = ?
                """,
                (JobStatus.INTERRUPTED.value, _now_iso(), JobStatus.RUNNING.value),
            )
            return cur.rowcount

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
        with self._lock, self.conn:
            self.conn.execute(
                """
                UPDATE workflow_runs
                SET status = ?, retry_count = ?, updated_at = ?
                WHERE id = ?
                """,
                (status, retry_count, _now_iso(), run_id),
            )
            row = self.conn.execute(
                "SELECT * FROM workflow_runs WHERE id = ?", (run_id,)
            ).fetchone()
            return self._row_to_workflow(row) if row else None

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
