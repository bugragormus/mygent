"""Typed domain entities and enums (schema v1)."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator

SCHEMA_VERSION = 1


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid4())


class CommercialStatus(str, Enum):
    ALLOWED = "allowed"
    RESTRICTED = "restricted"
    UNKNOWN = "unknown"


class ValidationStatus(str, Enum):
    VALIDATED = "validated"
    EXPERIMENTAL = "experimental"
    UNVERIFIED = "unverified"
    FAILED = "failed"


class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    INTERRUPTED = "interrupted"


class ReviewVerdict(str, Enum):
    PASS = "pass"
    RETRY = "retry"
    MANUAL = "manual"


class ModelDownloadStatus(str, Enum):
    QUEUED = "queued"
    DOWNLOADING = "downloading"
    VERIFYING = "verifying"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ModelDownloadJob(BaseModel):
    id: str = Field(default_factory=new_id)
    model_id: str
    repo: str
    revision: str
    status: ModelDownloadStatus = ModelDownloadStatus.QUEUED
    progress: float = 0.0
    bytes_downloaded: int = 0
    total_bytes: int = 0
    checksum: str | None = None
    local_path: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class Project(BaseModel):
    id: str = Field(default_factory=new_id)
    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    schema_version: int = SCHEMA_VERSION
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class Character(BaseModel):
    id: str = Field(default_factory=new_id)
    name: str = Field(min_length=1, max_length=120)
    is_synthetic: bool = True
    consent_note: str = "Fictional synthetic character"
    appearance: str = ""
    style: str = ""
    reference_asset_ids: list[str] = Field(default_factory=list)
    lora_path: str | None = None
    schema_version: int = SCHEMA_VERSION
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class ModelRecord(BaseModel):
    id: str
    repo: str
    revision: str
    runtime: str
    architecture: str
    capabilities: list[str] = Field(default_factory=list)
    quantization: str
    disk_bytes: int
    measured_peak_memory_mb: float | None = None
    license: str
    commercial_status: CommercialStatus = CommercialStatus.UNKNOWN
    checksum: str | None = None
    local_path: str | None = None
    validation_status: ValidationStatus = ValidationStatus.UNVERIFIED
    schema_version: int = SCHEMA_VERSION
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    @property
    def is_commercial_export_allowed(self) -> bool:
        return self.commercial_status == CommercialStatus.ALLOWED


class GenerationRequest(BaseModel):
    model_id: str = "z-image-turbo-q4"
    prompt: str = Field(min_length=1, max_length=2000)
    negative_prompt: str | None = Field(default=None, max_length=1000)
    width: int = Field(default=512, ge=256, le=2048)
    height: int = Field(default=512, ge=256, le=2048)
    steps: int = Field(default=9, ge=1, le=50)
    seed: int = Field(default=42, ge=0, le=2**31 - 1)
    project_id: str | None = None
    character_id: str | None = None
    product_id: str | None = None
    campaign_id: str | None = None
    campaign_item_id: str | None = None
    workflow_run_id: str | None = None
    source_asset_id: str | None = None
    reference_asset_ids: list[str] = Field(default_factory=list, max_length=4)
    lora_id: str | None = None
    lora_scale: float = Field(default=0.8, ge=0.0, le=2.0)
    idempotency_key: str | None = Field(default=None, max_length=128)

    @field_validator("width", "height")
    @classmethod
    def must_be_multiple_of_16(cls, v: int) -> int:
        if v % 16 != 0:
            raise ValueError("width and height must be multiples of 16")
        return v

    @field_validator("prompt")
    @classmethod
    def strip_prompt(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("prompt cannot be blank")
        return s


class Job(BaseModel):
    id: str = Field(default_factory=new_id)
    idempotency_key: str | None = None
    workflow_run_id: str | None = None
    kind: str = "generate_image"
    status: JobStatus = JobStatus.QUEUED
    request: dict[str, Any]
    attempts: int = 0
    progress: float | None = None  # None means indeterminate
    error_code: str | None = None
    error_message: str | None = None
    asset_id: str | None = None
    heartbeat_at: datetime | None = None
    schema_version: int = SCHEMA_VERSION
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class Asset(BaseModel):
    id: str = Field(default_factory=new_id)
    project_id: str | None = None
    character_id: str | None = None
    product_id: str | None = None
    job_id: str | None = None
    parent_ids: list[str] = Field(default_factory=list)
    relative_path: str
    sha256: str
    byte_size: int
    width: int
    height: int
    prompt: str
    negative_prompt: str | None = None
    seed: int
    model_id: str
    model_revision: str
    params: dict[str, Any] = Field(default_factory=dict)
    synthetic_label: bool = True
    commercial_status: CommercialStatus = CommercialStatus.UNKNOWN
    approved: bool = False
    schema_version: int = SCHEMA_VERSION
    created_at: datetime = Field(default_factory=utc_now)


class Review(BaseModel):
    id: str = Field(default_factory=new_id)
    asset_id: str
    verdict: ReviewVerdict
    issues: list[str] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)
    suggested_changes: list[str] = Field(default_factory=list)
    scores: dict[str, float] | None = None
    reviewer_model: str
    schema_version: int = SCHEMA_VERSION
    created_at: datetime = Field(default_factory=utc_now)


class Approval(BaseModel):
    id: str = Field(default_factory=new_id)
    asset_id: str
    approved: bool
    commercial_export_requested: bool = False
    note: str = ""
    decided_at: datetime = Field(default_factory=utc_now)


class WorkflowRun(BaseModel):
    id: str = Field(default_factory=new_id)
    project_id: str | None = None
    character_id: str | None = None
    product_id: str | None = None
    brief: str
    status: str = "planned"
    retry_count: int = 0
    max_retries: int = 2
    plan: dict[str, Any] = Field(default_factory=dict)
    schema_version: int = SCHEMA_VERSION
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class AgentConfig(BaseModel):
    id: str = Field(default_factory=new_id)
    role: str
    model_id: str | None = None
    max_retries: int = 2
    timeout_s: int = 120
    enabled: bool = True
    schema_version: int = SCHEMA_VERSION
    updated_at: datetime = Field(default_factory=utc_now)


class AgentProfile(BaseModel):
    id: str = Field(default_factory=new_id)
    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    role: str = Field(min_length=1, max_length=80)
    system_prompt: str = ""
    model_id: str = "qwen3-4b-4bit"
    runtime: str = "mlx-lm"
    allowed_tools: list[str] = Field(default_factory=list)
    capabilities: list[str] = Field(default_factory=list)
    input_schema: dict[str, Any] = Field(default_factory=dict)
    output_schema: dict[str, Any] = Field(default_factory=dict)
    params: dict[str, Any] = Field(default_factory=dict)
    max_retries: int = Field(default=2, ge=0, le=5)
    execution_budget_s: int = Field(default=120, ge=10, le=600)
    enabled: bool = True
    is_template: bool = False
    schema_version: int = SCHEMA_VERSION
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class AgentMemoryEntry(BaseModel):
    id: str = Field(default_factory=new_id)
    agent_id: str
    project_id: str | None = None
    key: str = Field(min_length=1, max_length=120)
    value: str
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class AgentExecutionLog(BaseModel):
    id: str = Field(default_factory=new_id)
    agent_id: str
    project_id: str | None = None
    workflow_run_id: str | None = None
    job_id: str | None = None
    status: str  # succeeded | failed | cancelled | rejected
    input_payload: dict[str, Any] = Field(default_factory=dict)
    output_payload: dict[str, Any] = Field(default_factory=dict)
    error_message: str | None = None
    elapsed_ms: int = 0
    created_at: datetime = Field(default_factory=utc_now)
