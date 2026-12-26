"""FastAPI loopback application with token auth, restricted CORS, and SSE."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import secrets
import shutil
import subprocess
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

from studio import __version__
from studio.adapters.base import ImageAdapter
from studio.adapters.mflux import MfluxAdapter
from studio.adapters.mlx_agents import MlxLmPlanner, MlxVlmReviewer
from studio.adapters.mock import MockAdapter
from studio.adapters.routing import resolve_cached_snapshot
from studio.adapters.sdk import (
    ADAPTER_SDK_VERSION,
    build_default_adapter_registry,
    discover_local_runtimes,
)
from studio.agents.roles import PlannerProtocol, ReviewerProtocol
from studio.agents.runtime import AgentRuntimeService
from studio.hub.discovery import search_huggingface_models
from studio.config import Settings
from studio.domain.models import (
    AgentMemoryEntry,
    AgentProfile,
    Approval,
    Character,
    CommercialStatus,
    GenerationRequest,
    Project,
    WorkflowRun,
)
from studio.workflows.schema import WorkflowDefinition
from studio.scheduler.runner import AdmissionError, EventHub, Scheduler, free_disk_gb
from studio.storage.assets import PathSecurityError, safe_resolve
from studio.storage.downloads import DownloadAdmissionError, ModelDownloadManager
from studio.storage.repository import Repository
from studio.workflows.engine import WorkflowEngine, WorkflowRunRequest
from studio.workflows.graph_executor import GraphExecutor
from studio.workflows.graph_schema import (
    NODE_CATALOG,
    GraphNodeExecutionStatus,
    GraphNodeState,
    GraphPayload,
    GraphRunRecord,
    GraphWorkflow,
    validate_graph,
)

logger = logging.getLogger("studio.api")


class CreateVoiceProfileRequest(BaseModel):
    name: str
    description: str = ""
    model_id: str = "chatterbox-mtl-v3"
    language: str = "tr"
    voice_type: Literal["preset", "custom_preset", "reference"] = "preset"
    preset_voice: str | None = None
    style_params: dict[str, Any] = {}
    project_id: str | None = None
    character_id: str | None = None
    consent_confirmed: bool = False
    consent_note: str = ""
    commercial_allowed: bool = True


class UpdateVoiceProfileRequest(BaseModel):
    name: str | None = None
    description: str | None = None
    language: str | None = None
    preset_voice: str | None = None
    style_params: dict[str, Any] | None = None
    project_id: str | None = None
    character_id: str | None = None
    archived: bool | None = None
    change_note: str = "updated"


class AudioGenerateRequest(BaseModel):
    text: str
    voice_profile_id: str | None = None
    model_id: str | None = None
    language: str | None = None
    preset_voice: str | None = None
    speed: float = 1.0
    exaggeration: float = 0.3
    cfg_weight: float = 0.5
    temperature: float = 0.8
    normalize: bool = True
    project_id: str | None = None
    character_id: str | None = None


class AudioDialogueSegment(BaseModel):
    speaker: str
    voice_profile_id: str
    text: str
    language: str | None = None
    pause_s: float = 0.25


class AudioDialogueRequest(BaseModel):
    segments: list[AudioDialogueSegment]
    normalize: bool = True
    project_id: str | None = None


class UpscaleAssetRequest(BaseModel):
    resolution: int = 1024
    softness: float = 0.0
    seed: int = 42
    quantize: int | None = 4
    low_ram: bool = True


class ApproveRequest(BaseModel):
    approved: bool = True
    commercial_export_requested: bool = False
    note: str = ""


class CreateCharacterRequest(BaseModel):
    name: str
    consent_note: str = "Fictional synthetic character"
    appearance: str = ""
    style: str = ""
    reference_asset_ids: list[str] = []


class ModelDownloadRequest(BaseModel):
    model_id: str


class UpdateCharacterRequest(BaseModel):
    name: str | None = None
    consent_note: str | None = None
    appearance: str | None = None
    style: str | None = None
    reference_asset_ids: list[str] | None = None
    change_note: str = "profile updated"


class ImportAssetRequest(BaseModel):
    file_path: str
    project_id: str | None = None
    character_id: str | None = None
    attach_as_reference: bool = False
    label: str = ""
    notes: str = ""


class AddCharacterReferenceRequest(BaseModel):
    asset_id: str


class CreateAgentRequest(BaseModel):
    name: str
    description: str = ""
    role: str
    system_prompt: str = ""
    model_id: str = "qwen3-4b-4bit"
    runtime: str = "mlx-lm"
    allowed_tools: list[str] = []
    capabilities: list[str] = []
    params: dict[str, Any] = {}
    max_retries: int = 2
    execution_budget_s: int = 120
    enabled: bool = True


class UpdateAgentRequest(BaseModel):
    name: str | None = None
    description: str | None = None
    role: str | None = None
    system_prompt: str | None = None
    model_id: str | None = None
    runtime: str | None = None
    allowed_tools: list[str] | None = None
    capabilities: list[str] | None = None
    params: dict[str, Any] | None = None
    max_retries: int | None = None
    execution_budget_s: int | None = None
    enabled: bool | None = None


class MemoryUpsertRequest(BaseModel):
    key: str
    value: str
    project_id: str | None = None


class CreateProjectRequest(BaseModel):
    name: str
    description: str = ""


class UpdateProjectRequest(BaseModel):
    name: str | None = None
    description: str | None = None


class AssignRequest(BaseModel):
    kind: Literal["characters", "agents"]
    target_id: str


class CreateGraphRequest(BaseModel):
    name: str
    description: str = ""
    project_id: str | None = None
    graph: GraphPayload = GraphPayload()


class UpdateGraphRequest(BaseModel):
    name: str | None = None
    description: str | None = None
    project_id: str | None = None
    graph: GraphPayload | None = None


def _memory_free_pct() -> int | None:
    try:
        proc = subprocess.run(
            ["memory_pressure"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if proc.returncode != 0:
            return None
        match = re.search(r"System-wide memory free percentage:\s*([0-9]+)%", proc.stdout)
        return int(match.group(1)) if match else None
    except Exception:
        return None


def _build_adapter(settings: Settings) -> ImageAdapter:
    if settings.worker_mode == "mock":
        return MockAdapter()
    return MfluxAdapter()


class RegisterLoraRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    version: int = Field(default=1, ge=1)
    file_path: str = Field(min_length=1)
    base_model_id: str = Field(min_length=1)
    base_architecture: str = Field(min_length=1)
    base_revision: str = "unpinned"
    trigger_tokens: list[str] = Field(default_factory=list)
    recommended_strength: float = Field(default=0.8, ge=0.0, le=2.0)
    license: str = "unknown"
    commercial_allowed: bool = False
    dataset_id: str | None = None
    character_id: str | None = None
    project_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class UpdateLoraRequest(BaseModel):
    character_id: str | None = None
    project_id: str | None = None
    recommended_strength: float | None = Field(default=None, ge=0.0, le=2.0)
    trigger_tokens: list[str] | None = None
    archived: bool | None = None


class CreateDatasetRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    character_id: str | None = None
    project_id: str | None = None
    trigger_token: str = ""
    rights_confirmed: bool = False
    rights_note: str = ""
    commercial_allowed: bool = False


class AddDatasetItemRequest(BaseModel):
    image_path: str = Field(min_length=1)
    asset_id: str | None = None
    width: int = Field(default=0, ge=0)
    height: int = Field(default=0, ge=0)
    caption: str = ""
    split: str = "train"


class UpdateDatasetItemRequest(BaseModel):
    caption: str | None = None
    split: str | None = None
    excluded: bool | None = None


class CaptionDatasetItemRequest(BaseModel):
    trigger_token: str = ""
    extra_instruction: str = ""


class CreateVideoProjectRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    project_id: str | None = None
    character_id: str | None = None
    aspect: str = "9:16"
    quality: str = "1080p"
    fps: int = Field(default=30, ge=12, le=60)
    scenes: list[dict[str, Any]] = Field(default_factory=list)
    voiceover_asset_id: str | None = None
    bgm_path: str | None = None
    subtitles: list[dict[str, Any]] = Field(default_factory=list)
    commercial_allowed: bool = True


def create_app(
    settings: Settings | None = None,
    adapter: ImageAdapter | None = None,
    planner: PlannerProtocol | None = None,
    reviewer: ReviewerProtocol | None = None,
) -> FastAPI:
    cfg = settings or Settings()
    cfg.ensure_dirs()
    repo = Repository(cfg.db_path)
    events = EventHub()
    chosen_adapter = adapter or _build_adapter(cfg)
    scheduler = Scheduler(cfg, repo, chosen_adapter, events)
    chosen_planner = planner or (
        MlxLmPlanner(
            acquire_slot=lambda evt: scheduler.acquire_heavy_slot(evt, owner="mlx-lm:planner")
        )
        if cfg.agent_mode == "mlx"
        else None
    )
    chosen_reviewer = reviewer or (
        MlxVlmReviewer(
            assets_dir=cfg.assets_dir,
            acquire_slot=lambda evt: scheduler.acquire_heavy_slot(evt, owner="mlx-vlm:reviewer")
        )
        if cfg.agent_mode == "mlx"
        else None
    )
    workflow_engine = WorkflowEngine(
        repo, scheduler, planner=chosen_planner, reviewer=chosen_reviewer
    )
    download_manager = ModelDownloadManager(
        repo,
        cfg.cache_dir,
        safety_margin_gb=cfg.min_free_disk_gb,
        on_event=events.publish,
    )
    workflow_lock = threading.Lock()
    active_workflow_cancel: dict[str, threading.Event] = {}
    graph_run_lock = threading.Lock()
    active_graph_cancel: dict[str, threading.Event] = {}
    adapter_registry = build_default_adapter_registry()
    agent_runtime = AgentRuntimeService(repo, scheduler)
    app_agent_runtime = agent_runtime
    graph_executor = GraphExecutor(
        repo,
        scheduler,
        agent_runtime,
        planner=chosen_planner,
        reviewer=chosen_reviewer,
        on_event=events.publish,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        scheduler.start()
        try:
            yield
        finally:
            scheduler.stop()
            repo.close()

    app = FastAPI(
        title="Local AI Creator Studio API",
        version=__version__,
        lifespan=lifespan,
    )
    app.state.settings = cfg
    app.state.repo = repo
    app.state.events = events
    app.state.scheduler = scheduler
    app.state.adapter = chosen_adapter
    app.state.agent_runtime = app_agent_runtime

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Authorization", "X-Studio-Token", "Content-Type"],
    )

    def require_auth(
        authorization: str | None = Header(default=None),
        x_studio_token: str | None = Header(default=None),
    ) -> None:
        token: str | None = None
        if authorization and authorization.startswith("Bearer "):
            token = authorization[7:].strip()
        elif x_studio_token:
            token = x_studio_token.strip()
        if not token or not secrets.compare_digest(token, cfg.session_token):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing session token",
            )

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "version": __version__,
            "schema_version": repo.schema_version,
        }

    @app.get("/system", dependencies=[Depends(require_auth)])
    def system_info() -> dict[str, Any]:
        return {
            "version": __version__,
            "worker_mode": cfg.worker_mode,
            "agent_mode": cfg.agent_mode,
            "runtime_available": chosen_adapter.probe(),
            "active_resource_owner": scheduler.active_owner,
            "capabilities": sorted(chosen_adapter.capabilities()),
            "free_disk_gb": round(free_disk_gb(cfg.assets_dir), 2),
            "min_free_disk_gb": cfg.min_free_disk_gb,
            "memory_free_pct": _memory_free_pct(),
        }

    @app.get("/models", dependencies=[Depends(require_auth)])
    def list_models() -> list[dict[str, Any]]:
        return [m.model_dump(mode="json") for m in repo.list_models()]

    @app.get("/models/status", dependencies=[Depends(require_auth)])
    def list_models_with_status() -> list[dict[str, Any]]:
        results = []
        for m in repo.list_models():
            cached = resolve_cached_snapshot(m.repo, m.revision) is not None
            compat, adapter_id = adapter_registry.classify_model(m, is_locally_cached=cached)
            row = m.model_dump(mode="json")
            row["locally_cached"] = cached
            row["compatibility_status"] = compat.value
            row["adapter_id"] = adapter_id
            row["executable"] = compat.value in {"installed", "supported"}
            results.append(row)
        return results

    @app.get("/hub/adapters", dependencies=[Depends(require_auth)])
    def list_hub_adapters(capability: str | None = None) -> dict[str, Any]:
        descs = (
            adapter_registry.find_for_capability(capability)
            if capability
            else adapter_registry.list_descriptors()
        )
        return {
            "sdk_version": ADAPTER_SDK_VERSION,
            "adapters": [d.to_dict() for d in descs],
        }

    @app.get("/hub/runtimes", dependencies=[Depends(require_auth)])
    def list_hub_runtimes() -> dict[str, Any]:
        probes = discover_local_runtimes()
        return {
            "sdk_version": ADAPTER_SDK_VERSION,
            "free_disk_gb": round(free_disk_gb(settings.data_dir), 2),
            "memory_free_pct": _memory_free_pct(),
            "runtimes": [p.to_dict() for p in probes],
        }

    @app.get("/hub/search", dependencies=[Depends(require_auth)])
    def hub_search(q: str = Query(min_length=1, max_length=120), limit: int = 15) -> dict[str, Any]:
        try:
            items = search_huggingface_models(q, adapter_registry, limit=limit)
        except RuntimeError as exc:
            raise HTTPException(
                status_code=503,
                detail={"code": "HUB_UNAVAILABLE", "message": str(exc)},
            ) from exc
        return {"query": q, "results": items}

    @app.post("/models/downloads/{download_id}/cancel", dependencies=[Depends(require_auth)])
    def cancel_model_download(download_id: str) -> dict[str, Any]:
        dl = download_manager.cancel_download(download_id)
        if not dl:
            raise HTTPException(status_code=404, detail="Download not found")
        return dl.model_dump(mode="json")

    @app.post("/models/downloads/{download_id}/resume", dependencies=[Depends(require_auth)], status_code=202)
    def resume_model_download(download_id: str) -> dict[str, Any]:
        try:
            dl = download_manager.resume_download(download_id)
        except DownloadAdmissionError as exc:
            http_status = 507 if exc.code == "DISK_FULL" else (409 if exc.code in {"DOWNLOAD_ACTIVE", "INVALID_STATE"} else 400)
            raise HTTPException(
                status_code=http_status,
                detail={"code": exc.code, "message": exc.message},
            ) from exc
        if not dl:
            raise HTTPException(status_code=404, detail="Download not found")
        return dl.model_dump(mode="json")

    @app.post("/models/download", dependencies=[Depends(require_auth)], status_code=202)
    def download_model(body: ModelDownloadRequest) -> dict[str, Any]:
        model = repo.get_model(body.model_id)
        if not model:
            raise HTTPException(
                status_code=404,
                detail={"code": "MODEL_NOT_FOUND", "message": f"Model '{body.model_id}' not found."},
            )
        try:
            dl = download_manager.start_download(model)
        except DownloadAdmissionError as exc:
            http_status = 507 if exc.code == "DISK_FULL" else (409 if exc.code == "DOWNLOAD_ACTIVE" else 400)
            raise HTTPException(
                status_code=http_status,
                detail={"code": exc.code, "message": exc.message},
            ) from exc
        return dl.model_dump(mode="json")

    @app.get("/models/downloads", dependencies=[Depends(require_auth)])
    def list_model_downloads(limit: int = 50) -> list[dict[str, Any]]:
        bounded = max(1, min(limit, 200))
        return [d.model_dump(mode="json") for d in repo.list_model_downloads(bounded)]

    @app.get("/models/downloads/{download_id}", dependencies=[Depends(require_auth)])
    def get_model_download(download_id: str) -> dict[str, Any]:
        dl = repo.get_model_download(download_id)
        if not dl:
            raise HTTPException(status_code=404, detail="Download not found")
        return dl.model_dump(mode="json")

    @app.get("/jobs", dependencies=[Depends(require_auth)])
    def list_jobs(limit: int = 50) -> list[dict[str, Any]]:
        bounded = max(1, min(limit, 200))
        return [j.model_dump(mode="json") for j in repo.list_jobs(bounded)]

    @app.get("/jobs/{job_id}", dependencies=[Depends(require_auth)])
    def get_job(job_id: str) -> dict[str, Any]:
        job = repo.get_job(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        return job.model_dump(mode="json")

    @app.post("/jobs/generate", dependencies=[Depends(require_auth)], status_code=202)
    def generate(req: GenerationRequest) -> dict[str, Any]:
        # Auto-resolve character and locked product references (max 4, product locked refs prioritized)
        resolved_refs: list[str] = list(req.reference_asset_ids)
        if req.product_id:
            product = repo.products.get_product(req.product_id)
            if not product:
                raise HTTPException(status_code=404, detail={"code": "PRODUCT_NOT_FOUND", "message": "Product not found."})
            prod_refs = list(product["locked_reference_ids"] or product["reference_asset_ids"])
            for rid in prod_refs:
                if rid not in resolved_refs:
                    resolved_refs.append(rid)
        if req.character_id:
            char = repo.get_character(req.character_id)
            if char:
                for rid in char.reference_asset_ids:
                    if rid not in resolved_refs:
                        resolved_refs.append(rid)
        if resolved_refs and resolved_refs != list(req.reference_asset_ids):
            model = repo.get_model(req.model_id)
            if not model or "image-edit" not in model.capabilities:
                raise HTTPException(
                    status_code=400,
                    detail={
                        "code": "REFERENCE_MODEL_REQUIRED",
                        "message": f"Model '{req.model_id}' does not support reference-conditioned generation. Use flux2-klein-4b-q4.",
                    },
                )
            req = req.model_copy(update={"reference_asset_ids": resolved_refs[:4]})
        try:
            job, created = scheduler.enqueue_generation(req)
        except AdmissionError as exc:
            http_status = 507 if exc.code == "DISK_FULL" else 400
            raise HTTPException(
                status_code=http_status,
                detail={"code": exc.code, "message": exc.message},
            ) from exc
        return {"job": job.model_dump(mode="json"), "created": created}

    @app.post("/jobs/{job_id}/cancel", dependencies=[Depends(require_auth)])
    def cancel_job(job_id: str) -> dict[str, Any]:
        job = scheduler.cancel_job(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        return job.model_dump(mode="json")

    @app.post("/jobs/{job_id}/resume", dependencies=[Depends(require_auth)])
    def resume_job(job_id: str) -> dict[str, Any]:
        try:
            job = scheduler.resume_job(job_id)
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        return job.model_dump(mode="json")

    @app.get("/assets", dependencies=[Depends(require_auth)])
    def list_assets(limit: int = 100) -> list[dict[str, Any]]:
        bounded = max(1, min(limit, 500))
        return [a.model_dump(mode="json") for a in repo.list_assets(bounded)]

    @app.get("/assets/{asset_id}", dependencies=[Depends(require_auth)])
    def get_asset(asset_id: str) -> dict[str, Any]:
        asset = repo.get_asset(asset_id)
        if not asset:
            raise HTTPException(status_code=404, detail="Asset not found")
        return asset.model_dump(mode="json")

    @app.post("/assets/import", dependencies=[Depends(require_auth)], status_code=201)
    def import_local_asset(body: ImportAssetRequest) -> dict[str, Any]:
        from studio.storage.importer import (
            AssetImportError,
            build_import_params,
            validate_and_copy_import,
        )

        if body.project_id and not repo.projects.get_project(body.project_id):
            raise HTTPException(status_code=404, detail="Project not found")
        if body.character_id and not repo.get_character(body.character_id):
            raise HTTPException(status_code=404, detail="Character not found")

        from studio.domain.models import Asset, new_id
        asset_id = new_id()
        try:
            media, rel_path, digest, byte_size, original_name = validate_and_copy_import(
                body.file_path,
                assets_dir=cfg.assets_dir,
                asset_id=asset_id,
            )
        except AssetImportError as exc:
            raise HTTPException(
                status_code=exc.status_code,
                detail={"code": exc.code, "message": exc.message},
            ) from exc

        if body.attach_as_reference and body.character_id and media.media_type != "image":
            # Clean up copied file if caller tried to attach non-image as character reference
            try:
                safe_resolve(cfg.assets_dir, rel_path).unlink(missing_ok=True)
            except Exception:
                pass
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "INVALID_REFERENCE_MEDIA",
                    "message": "Only PNG, JPEG, or WebP images can be attached as character references.",
                },
            )

        display_label = body.label.strip() or original_name
        asset = Asset(
            id=asset_id,
            project_id=body.project_id,
            character_id=body.character_id,
            job_id=None,
            parent_ids=[],
            relative_path=rel_path,
            sha256=digest,
            byte_size=byte_size,
            width=media.width,
            height=media.height,
            prompt=display_label,
            negative_prompt=None,
            seed=0,
            model_id="local-import",
            model_revision="v1",
            params=build_import_params(
                media=media,
                original_filename=original_name,
                notes=body.notes,
            ),
            synthetic_label=False,
            commercial_status=CommercialStatus.RESTRICTED,
            approved=False,
        )
        repo.create_asset(asset)

        character_payload: dict[str, Any] | None = None
        if body.attach_as_reference and body.character_id:
            char = repo.get_character(body.character_id)
            if char is not None:
                refs = list(char.reference_asset_ids)
                if asset.id not in refs:
                    refs.append(asset.id)
                updated_char = repo.update_character(
                    body.character_id,
                    {"reference_asset_ids": refs},
                    change_note=f"imported reference {original_name}",
                )
                if updated_char is not None:
                    character_payload = updated_char.model_dump(mode="json")

        return {
            "asset": asset.model_dump(mode="json"),
            "media_type": media.media_type,
            "mime_type": media.mime_type,
            "character": character_payload,
        }

    @app.get("/assets/{asset_id}/file", dependencies=[Depends(require_auth)])
    def get_asset_file(asset_id: str) -> FileResponse:
        from studio.storage.importer import mime_for_path

        asset = repo.get_asset(asset_id)
        if not asset:
            raise HTTPException(status_code=404, detail="Asset not found")
        try:
            path = safe_resolve(cfg.assets_dir, asset.relative_path)
        except PathSecurityError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if not path.exists():
            raise HTTPException(status_code=404, detail="Asset file missing on disk")
        ext = path.suffix.lower() or ".png"
        return FileResponse(
            path,
            media_type=mime_for_path(asset.relative_path),
            filename=f"{asset.id}{ext}",
            headers={
                "X-Commercial-Status": asset.commercial_status.value,
                "X-Synthetic-Label": "true" if asset.synthetic_label else "false",
            },
        )

    @app.get("/assets/{asset_id}/export", dependencies=[Depends(require_auth)])
    def export_asset(
        asset_id: str,
        mode: Literal["internal", "commercial"] = Query(default="internal"),
    ) -> FileResponse:
        from studio.storage.importer import mime_for_path

        asset = repo.get_asset(asset_id)
        if not asset:
            raise HTTPException(status_code=404, detail="Asset not found")
        if mode == "commercial" and asset.commercial_status != CommercialStatus.ALLOWED:
            raise HTTPException(
                status_code=403,
                detail={
                    "code": "COMMERCIAL_EXPORT_BLOCKED",
                    "message": (
                        f"Asset commercial status is '{asset.commercial_status.value}'; "
                        "commercial export is blocked."
                    ),
                },
            )
        try:
            path = safe_resolve(cfg.assets_dir, asset.relative_path)
        except PathSecurityError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if not path.exists():
            raise HTTPException(status_code=404, detail="Asset file missing on disk")
        ext = path.suffix.lower() or ".png"
        return FileResponse(
            path,
            media_type=mime_for_path(asset.relative_path),
            filename=f"{asset.id}_{mode}{ext}",
            headers={
                "X-Export-Mode": mode,
                "X-Commercial-Status": asset.commercial_status.value,
                "X-Synthetic-Label": "true" if asset.synthetic_label else "false",
            },
        )

    @app.post("/assets/{asset_id}/approve", dependencies=[Depends(require_auth)])
    def approve_asset(asset_id: str, body: ApproveRequest) -> dict[str, Any]:
        asset = repo.get_asset(asset_id)
        if not asset:
            raise HTTPException(status_code=404, detail="Asset not found")
        if (
            body.commercial_export_requested
            and asset.commercial_status != CommercialStatus.ALLOWED
        ):
            raise HTTPException(
                status_code=403,
                detail={
                    "code": "COMMERCIAL_EXPORT_BLOCKED",
                    "message": (
                        f"Asset commercial status is '{asset.commercial_status.value}'; "
                        "commercial export is blocked."
                    ),
                },
            )
        approval = repo.record_approval(
            Approval(
                asset_id=asset_id,
                approved=body.approved,
                commercial_export_requested=body.commercial_export_requested,
                note=body.note,
            )
        )
        events.publish("asset_approved", approval.model_dump(mode="json"))
        return approval.model_dump(mode="json")

    @app.get("/characters", dependencies=[Depends(require_auth)])
    def list_characters() -> list[dict[str, Any]]:
        return [c.model_dump(mode="json") for c in repo.list_characters()]

    @app.post("/characters", dependencies=[Depends(require_auth)], status_code=201)
    def create_character(body: CreateCharacterRequest) -> dict[str, Any]:
        char = repo.create_character(
            Character(
                name=body.name,
                is_synthetic=True,
                consent_note=body.consent_note,
                appearance=body.appearance,
                style=body.style,
                reference_asset_ids=body.reference_asset_ids,
            )
        )
        return char.model_dump(mode="json")

    @app.get("/characters/{character_id}", dependencies=[Depends(require_auth)])
    def get_character(character_id: str) -> dict[str, Any]:
        c = repo.get_character(character_id)
        if not c:
            raise HTTPException(status_code=404, detail="Character not found")
        return c.model_dump(mode="json")

    @app.put("/characters/{character_id}", dependencies=[Depends(require_auth)])
    def update_character(character_id: str, body: UpdateCharacterRequest) -> dict[str, Any]:
        updates = body.model_dump(exclude_none=True)
        note = updates.pop("change_note", "profile updated")
        updated = repo.update_character(character_id, updates, change_note=note)
        if not updated:
            raise HTTPException(status_code=404, detail="Character not found")
        return updated.model_dump(mode="json")

    @app.get("/characters/{character_id}/versions", dependencies=[Depends(require_auth)])
    def list_character_versions(character_id: str) -> list[dict[str, Any]]:
        if not repo.get_character(character_id):
            raise HTTPException(status_code=404, detail="Character not found")
        return repo.list_character_versions(character_id)

    @app.post("/characters/{character_id}/references", dependencies=[Depends(require_auth)])
    def add_character_reference(
        character_id: str, body: AddCharacterReferenceRequest
    ) -> dict[str, Any]:
        char = repo.get_character(character_id)
        if not char:
            raise HTTPException(status_code=404, detail="Character not found")
        if not repo.get_asset(body.asset_id):
            raise HTTPException(status_code=404, detail="Reference asset not found")
        refs = list(char.reference_asset_ids)
        if body.asset_id not in refs:
            refs.append(body.asset_id)
        updated = repo.update_character(
            character_id,
            {"reference_asset_ids": refs},
            change_note=f"added reference {body.asset_id[:8]}",
        )
        assert updated is not None
        return updated.model_dump(mode="json")

    @app.delete("/characters/{character_id}", dependencies=[Depends(require_auth)])
    def delete_character(character_id: str) -> dict[str, Any]:
        if not repo.delete_character(character_id):
            raise HTTPException(status_code=404, detail="Character not found")
        return {"deleted": True, "id": character_id}

    # ---- M3.2 Agent Studio CRUD, memory & execution history ----
    @app.get("/agents", dependencies=[Depends(require_auth)])
    def list_agents() -> list[dict[str, Any]]:
        return [a.model_dump(mode="json") for a in repo.agents.list_agents()]

    @app.get("/agents/{agent_id}", dependencies=[Depends(require_auth)])
    def get_agent(agent_id: str) -> dict[str, Any]:
        agent = repo.agents.get_agent(agent_id)
        if not agent:
            raise HTTPException(status_code=404, detail="Agent not found")
        return agent.model_dump(mode="json")

    @app.post("/agents", dependencies=[Depends(require_auth)], status_code=201)
    def create_agent(body: CreateAgentRequest) -> dict[str, Any]:
        if repo.get_model(body.model_id) is None:
            raise HTTPException(status_code=400, detail=f"Model '{body.model_id}' not in registry")
        agent = repo.agents.create_agent(
            AgentProfile(**body.model_dump(), is_template=False)
        )
        return agent.model_dump(mode="json")

    @app.put("/agents/{agent_id}", dependencies=[Depends(require_auth)])
    def update_agent(agent_id: str, body: UpdateAgentRequest) -> dict[str, Any]:
        if body.model_id is not None and repo.get_model(body.model_id) is None:
            raise HTTPException(status_code=400, detail=f"Model '{body.model_id}' not in registry")
        updated = repo.agents.update_agent(agent_id, body.model_dump(exclude_none=True))
        if not updated:
            raise HTTPException(status_code=404, detail="Agent not found")
        return updated.model_dump(mode="json")

    @app.delete("/agents/{agent_id}", dependencies=[Depends(require_auth)])
    def delete_agent(agent_id: str) -> dict[str, Any]:
        if not repo.agents.delete_agent(agent_id):
            raise HTTPException(status_code=404, detail="Agent not found")
        return {"deleted": True, "id": agent_id}

    @app.get("/agents/{agent_id}/memory", dependencies=[Depends(require_auth)])
    def list_agent_memory(agent_id: str, project_id: str | None = None) -> list[dict[str, Any]]:
        if not repo.agents.get_agent(agent_id):
            raise HTTPException(status_code=404, detail="Agent not found")
        return [m.model_dump(mode="json") for m in repo.agents.list_memory(agent_id, project_id=project_id)]

    @app.post("/agents/{agent_id}/memory", dependencies=[Depends(require_auth)], status_code=201)
    def upsert_agent_memory(agent_id: str, body: MemoryUpsertRequest) -> dict[str, Any]:
        if not repo.agents.get_agent(agent_id):
            raise HTTPException(status_code=404, detail="Agent not found")
        entry = repo.agents.upsert_memory(
            AgentMemoryEntry(agent_id=agent_id, project_id=body.project_id, key=body.key, value=body.value)
        )
        return entry.model_dump(mode="json")

    @app.get("/agents/{agent_id}/executions", dependencies=[Depends(require_auth)])
    def list_agent_executions(agent_id: str, limit: int = 50) -> list[dict[str, Any]]:
        if not repo.agents.get_agent(agent_id):
            raise HTTPException(status_code=404, detail="Agent not found")
        bounded = max(1, min(limit, 200))
        return [e.model_dump(mode="json") for e in repo.agents.list_executions(agent_id, limit=bounded)]

    @app.get("/assets/{asset_id}/reviews", dependencies=[Depends(require_auth)])
    def list_asset_reviews(asset_id: str) -> list[dict[str, Any]]:
        if not repo.get_asset(asset_id):
            raise HTTPException(status_code=404, detail="Asset not found")
        return [r.model_dump(mode="json") for r in repo.list_reviews_for_asset(asset_id)]

    @app.delete("/assets/{asset_id}", dependencies=[Depends(require_auth)])
    def delete_asset(asset_id: str) -> dict[str, Any]:
        deleted = repo.delete_asset(asset_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Asset not found")
        try:
            path = safe_resolve(cfg.assets_dir, deleted.relative_path)
            if path.exists():
                path.unlink(missing_ok=True)
        except PathSecurityError as exc:
            logger.warning("Refused deleting unsafe asset path for %s: %s", asset_id, exc)
            events.publish("security_warning", {"asset_id": asset_id, "error": str(exc)})
        events.publish("asset_deleted", {"id": asset_id})
        return {"deleted": True, "id": asset_id}

    @app.delete("/jobs/{job_id}", dependencies=[Depends(require_auth)])
    def delete_job(job_id: str) -> dict[str, Any]:
        job = repo.get_job(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        if job.status.value == "running":
            raise HTTPException(
                status_code=409,
                detail="Cannot delete a running job. Cancel it first.",
            )
        repo.delete_job(job_id)
        return {"deleted": True, "id": job_id}

    @app.get("/workflows", dependencies=[Depends(require_auth)])
    def list_workflows(limit: int = 50) -> list[dict[str, Any]]:
        bounded = max(1, min(limit, 200))
        return [w.model_dump(mode="json") for w in repo.list_workflow_runs(bounded)]

    @app.get("/workflows/{run_id}", dependencies=[Depends(require_auth)])
    def get_workflow(run_id: str) -> dict[str, Any]:
        run = repo.get_workflow_run(run_id)
        if not run:
            raise HTTPException(status_code=404, detail="Workflow run not found")
        return run.model_dump(mode="json")

    @app.post("/workflows/{run_id}/cancel", dependencies=[Depends(require_auth)])
    def cancel_workflow(run_id: str) -> dict[str, Any]:
        run = repo.get_workflow_run(run_id)
        if not run:
            raise HTTPException(status_code=404, detail="Workflow run not found")
        with workflow_lock:
            evt = active_workflow_cancel.get(run_id)
            if evt is not None:
                evt.set()
        for j in repo.list_jobs(limit=200):
            if j.workflow_run_id == run_id and j.status.value in {"queued", "running"}:
                scheduler.cancel_job(j.id)
        updated = repo.update_workflow_run(run_id, status="cancelled", retry_count=run.retry_count)
        return (updated or run).model_dump(mode="json")

    @app.delete("/workflows/{run_id}", dependencies=[Depends(require_auth)])
    def delete_workflow(run_id: str) -> dict[str, Any]:
        run = repo.get_workflow_run(run_id)
        if not run:
            raise HTTPException(status_code=404, detail="Workflow run not found")
        with workflow_lock:
            if run_id in active_workflow_cancel:
                raise HTTPException(
                    status_code=409,
                    detail="Cannot delete an active workflow. Cancel it first.",
                )
        repo.delete_workflow_run(run_id)
        return {"deleted": True, "id": run_id}

    @app.post("/workflows/run", dependencies=[Depends(require_auth)], status_code=202)
    def run_workflow(body: WorkflowRunRequest) -> dict[str, Any]:
        if body.character_id:
            chars = {c.id for c in repo.list_characters()}
            if body.character_id not in chars:
                raise HTTPException(
                    status_code=400,
                    detail=f"Character '{body.character_id}' not found",
                )
        with workflow_lock:
            if active_workflow_cancel:
                raise HTTPException(
                    status_code=409,
                    detail={
                        "code": "WORKFLOW_BUSY",
                        "message": "Another workflow is already running. Cancel it or wait for it to finish.",
                    },
                )
            run = repo.create_workflow_run(
                WorkflowRun(
                    project_id=body.project_id,
                    character_id=body.character_id,
                    brief=body.brief,
                    status="running",
                    retry_count=0,
                    max_retries=min(body.max_retries, 2),
                    plan={},
                )
            )
            cancel_evt = threading.Event()
            active_workflow_cancel[run.id] = cancel_evt

        events.publish("workflow_updated", run.model_dump(mode="json"))

        def _worker() -> None:
            try:
                result = workflow_engine.execute(
                    body,
                    cancel_event=cancel_evt,
                    existing_run=run,
                    on_event=events.publish,
                )
                events.publish("workflow_completed", result["workflow_run"])
            except Exception as exc:
                failed = repo.update_workflow_run(
                    run.id, status="failed", retry_count=run.retry_count
                )
                events.publish(
                    "workflow_failed",
                    {
                        "id": run.id,
                        "status": failed.status if failed else "failed",
                        "error": str(exc),
                    },
                )
            finally:
                with workflow_lock:
                    active_workflow_cancel.pop(run.id, None)

        threading.Thread(
            target=_worker, name=f"workflow-{run.id[:8]}", daemon=True
        ).start()
        return {"workflow_run": run.model_dump(mode="json"), "started": True}

    # ---- M3.5 Projects & versioned workflow definitions ----
    @app.get("/projects", dependencies=[Depends(require_auth)])
    def list_projects() -> list[dict[str, Any]]:
        return [p.model_dump(mode="json") for p in repo.projects.list_projects()]

    @app.post("/projects", dependencies=[Depends(require_auth)], status_code=201)
    def create_project(body: CreateProjectRequest) -> dict[str, Any]:
        p = repo.projects.create_project(Project(name=body.name, description=body.description))
        return p.model_dump(mode="json")

    @app.put("/projects/{project_id}", dependencies=[Depends(require_auth)])
    def update_project(project_id: str, body: UpdateProjectRequest) -> dict[str, Any]:
        updated = repo.projects.update_project(project_id, name=body.name, description=body.description)
        if not updated:
            raise HTTPException(status_code=404, detail="Project not found")
        return updated.model_dump(mode="json")

    @app.delete("/projects/{project_id}", dependencies=[Depends(require_auth)])
    def delete_project(project_id: str) -> dict[str, Any]:
        if not repo.projects.delete_project(project_id):
            raise HTTPException(status_code=404, detail="Project not found")
        return {"deleted": True, "id": project_id}

    @app.get("/projects/{project_id}/assets", dependencies=[Depends(require_auth)])
    def list_project_assets(project_id: str) -> list[dict[str, Any]]:
        if not repo.projects.get_project(project_id):
            raise HTTPException(status_code=404, detail="Project not found")
        return [a.model_dump(mode="json") for a in repo.list_assets(limit=500) if a.project_id == project_id]

    @app.get("/projects/{project_id}/assignments", dependencies=[Depends(require_auth)])
    def list_project_assignments(project_id: str) -> dict[str, Any]:
        if not repo.projects.get_project(project_id):
            raise HTTPException(status_code=404, detail="Project not found")
        return repo.projects.list_assignments(project_id)

    @app.post("/projects/{project_id}/assignments", dependencies=[Depends(require_auth)], status_code=201)
    def assign_to_project(project_id: str, body: AssignRequest) -> dict[str, Any]:
        if not repo.projects.get_project(project_id):
            raise HTTPException(status_code=404, detail="Project not found")
        repo.projects.assign(project_id, body.kind, body.target_id)
        return repo.projects.list_assignments(project_id)

    @app.get("/workflow-definitions", dependencies=[Depends(require_auth)])
    def list_workflow_definitions() -> list[dict[str, Any]]:
        return [w.model_dump(mode="json") for w in repo.projects.list_workflow_definitions()]

    @app.post("/workflow-definitions", dependencies=[Depends(require_auth)], status_code=201)
    def create_workflow_definition(body: WorkflowDefinition) -> dict[str, Any]:
        created = repo.projects.create_workflow_definition(body)
        return created.model_dump(mode="json")

    @app.delete("/workflow-definitions/{wf_id}", dependencies=[Depends(require_auth)])
    def delete_workflow_definition(wf_id: str) -> dict[str, Any]:
        if not repo.projects.delete_workflow_definition(wf_id):
            raise HTTPException(status_code=404, detail="Workflow definition not found")
        return {"deleted": True, "id": wf_id}

    # ---- Phase 5 Visual Workflow Studio (Graph DAGs & Runs) ----
    @app.get("/graph-catalog", dependencies=[Depends(require_auth)])
    def get_graph_catalog() -> dict[str, Any]:
        return {"nodes": [n.model_dump(mode="json") for n in NODE_CATALOG]}

    @app.get("/graphs", dependencies=[Depends(require_auth)])
    def list_graphs(project_id: str | None = None) -> list[dict[str, Any]]:
        return [g.model_dump(mode="json") for g in repo.graphs.list_workflows(project_id=project_id)]

    @app.post("/graphs", dependencies=[Depends(require_auth)], status_code=201)
    def create_graph(body: CreateGraphRequest) -> dict[str, Any]:
        wf = repo.graphs.create_workflow(
            GraphWorkflow(
                name=body.name,
                description=body.description,
                project_id=body.project_id,
                graph=body.graph,
            )
        )
        return wf.model_dump(mode="json")

    @app.get("/graphs/{graph_id}", dependencies=[Depends(require_auth)])
    def get_graph(graph_id: str) -> dict[str, Any]:
        wf = repo.graphs.get_workflow(graph_id)
        if not wf:
            raise HTTPException(status_code=404, detail="Graph workflow not found")
        return wf.model_dump(mode="json")

    @app.put("/graphs/{graph_id}", dependencies=[Depends(require_auth)])
    def update_graph(graph_id: str, body: UpdateGraphRequest) -> dict[str, Any]:
        try:
            updated = repo.graphs.update_workflow(
                graph_id,
                name=body.name,
                description=body.description,
                project_id=body.project_id,
                graph=body.graph,
            )
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        if not updated:
            raise HTTPException(status_code=404, detail="Graph workflow not found")
        return updated.model_dump(mode="json")

    @app.delete("/graphs/{graph_id}", dependencies=[Depends(require_auth)])
    def delete_graph(graph_id: str) -> dict[str, Any]:
        if not repo.graphs.delete_workflow(graph_id):
            raise HTTPException(status_code=404, detail="Graph workflow not found or is a protected template")
        return {"deleted": True, "id": graph_id}

    @app.post("/graphs/{graph_id}/validate", dependencies=[Depends(require_auth)])
    def validate_graph_endpoint(graph_id: str) -> dict[str, Any]:
        wf = repo.graphs.get_workflow(graph_id)
        if not wf:
            raise HTTPException(status_code=404, detail="Graph workflow not found")
        res = validate_graph(
            wf.graph,
            available_models={m.id for m in repo.list_models()},
            available_agents={a.id for a in repo.agents.list_agents()},
        )
        return res.model_dump(mode="json")

    @app.post("/graphs/{graph_id}/publish", dependencies=[Depends(require_auth)])
    def publish_graph(graph_id: str) -> dict[str, Any]:
        wf = repo.graphs.get_workflow(graph_id)
        if not wf:
            raise HTTPException(status_code=404, detail="Graph workflow not found")
        res = validate_graph(
            wf.graph,
            available_models={m.id for m in repo.list_models()},
            available_agents={a.id for a in repo.agents.list_agents()},
        )
        if not res.valid:
            raise HTTPException(status_code=400, detail={"code": "INVALID_GRAPH", "errors": res.errors})
        pub = repo.graphs.publish_workflow(graph_id)
        assert pub is not None
        return pub.model_dump(mode="json")

    @app.post("/graphs/{graph_id}/duplicate", dependencies=[Depends(require_auth)], status_code=201)
    def duplicate_graph(graph_id: str) -> dict[str, Any]:
        cloned = repo.graphs.duplicate_workflow(graph_id)
        if not cloned:
            raise HTTPException(status_code=404, detail="Graph workflow not found")
        return cloned.model_dump(mode="json")

    @app.post("/graphs/{graph_id}/run", dependencies=[Depends(require_auth)], status_code=202)
    def run_graph(graph_id: str) -> dict[str, Any]:
        wf = repo.graphs.get_workflow(graph_id)
        if not wf:
            raise HTTPException(status_code=404, detail="Graph workflow not found")
        res = validate_graph(
            wf.graph,
            available_models={m.id for m in repo.list_models()},
            available_agents={a.id for a in repo.agents.list_agents()},
        )
        if not res.valid:
            raise HTTPException(status_code=400, detail={"code": "INVALID_GRAPH", "errors": res.errors})

        with graph_run_lock:
            if active_graph_cancel:
                raise HTTPException(
                    status_code=409,
                    detail={"code": "GRAPH_BUSY", "message": "Another graph workflow is currently running."},
                )
            run = repo.graphs.create_run(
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
            cancel_evt = threading.Event()
            active_graph_cancel[run.id] = cancel_evt

        def _worker() -> None:
            try:
                finished = graph_executor.execute(wf, existing_run=run, cancel_event=cancel_evt)
                events.publish("graph_run_completed", finished.model_dump(mode="json"))
            except Exception as exc:
                run.status = "failed"
                run.error_message = str(exc)
                repo.graphs.update_run(run)
                events.publish("graph_run_completed", run.model_dump(mode="json"))
            finally:
                with graph_run_lock:
                    active_graph_cancel.pop(run.id, None)

        threading.Thread(target=_worker, name=f"graph-{run.id[:8]}", daemon=True).start()
        return run.model_dump(mode="json")

    @app.get("/graph-runs", dependencies=[Depends(require_auth)])
    def list_graph_runs(graph_id: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        bounded = max(1, min(limit, 200))
        return [r.model_dump(mode="json") for r in repo.graphs.list_runs(graph_id=graph_id, limit=bounded)]

    @app.get("/graph-runs/{run_id}", dependencies=[Depends(require_auth)])
    def get_graph_run(run_id: str) -> dict[str, Any]:
        r = repo.graphs.get_run(run_id)
        if not r:
            raise HTTPException(status_code=404, detail="Graph run not found")
        return r.model_dump(mode="json")

    @app.post("/graph-runs/{run_id}/cancel", dependencies=[Depends(require_auth)])
    def cancel_graph_run(run_id: str) -> dict[str, Any]:
        r = repo.graphs.get_run(run_id)
        if not r:
            raise HTTPException(status_code=404, detail="Graph run not found")
        with graph_run_lock:
            evt = active_graph_cancel.get(run_id)
            if evt is not None:
                evt.set()
        r.status = "cancelled"
        updated = repo.graphs.update_run(r)
        return updated.model_dump(mode="json")

    @app.post("/graph-runs/{run_id}/approve", dependencies=[Depends(require_auth)])
    def approve_graph_run(run_id: str, body: ApproveRequest) -> dict[str, Any]:
        run = repo.graphs.get_run(run_id)
        if not run:
            raise HTTPException(status_code=404, detail="Graph run not found")
        if run.status != "awaiting_human_approval":
            raise HTTPException(
                status_code=409,
                detail={"code": "NOT_AWAITING_APPROVAL", "status": run.status},
            )
        wf = repo.graphs.get_workflow(run.graph_id)
        if not wf:
            raise HTTPException(status_code=404, detail="Graph workflow not found")
        app_state = next(
            (st for st in run.node_states.values() if st.status == GraphNodeExecutionStatus.AWAITING_HUMAN_APPROVAL),
            None,
        )
        if app_state and app_state.asset_id:
            asset = repo.get_asset(app_state.asset_id)
            if asset:
                approval = Approval(
                    asset_id=asset.id,
                    approved=body.approved,
                    commercial_export_requested=body.commercial_export_requested,
                    note=body.note,
                )
                repo.record_approval(approval)
        executor = GraphExecutor(
            repo=repo,
            scheduler=scheduler,
            agent_runtime=agent_runtime,
            planner=planner,
            reviewer=reviewer,
            on_event=events.publish,
        )
        resumed = executor.resume_after_approval(
            wf,
            run,
            approved=body.approved,
            note=body.note,
        )
        events.publish("graph_run_completed", resumed.model_dump(mode="json"))
        return resumed.model_dump(mode="json")

    @app.post("/assets/{asset_id}/evaluate-aesthetic", dependencies=[Depends(require_auth)])
    def evaluate_asset_aesthetic(asset_id: str) -> dict[str, Any]:
        from studio.adapters.photoagent import PhotoAgentAdapter

        asset = repo.get_asset(asset_id)
        if not asset:
            raise HTTPException(status_code=404, detail="Asset not found")
        adapter_pa = PhotoAgentAdapter()
        ok, reason = adapter_pa.is_available()
        if not ok:
            raise HTTPException(
                status_code=503,
                detail={"code": "PHOTOAGENT_UNAVAILABLE", "message": reason},
            )
        img_path = safe_resolve(settings.assets_dir, asset.relative_path)
        with scheduler.acquire_heavy_slot(owner=f"photoagent:{asset.id[:8]}"):
            ev = adapter_pa.evaluate_image(img_path, asset_id=asset.id)
        return ev.to_dict()

    @app.post("/assets/{asset_id}/upscale", dependencies=[Depends(require_auth)], status_code=201)
    def upscale_asset(asset_id: str, body: UpscaleAssetRequest) -> dict[str, Any]:
        import hashlib
        from studio.adapters.seedvr2 import (
            SEEDVR2_MODEL_ID,
            SEEDVR2_REVISION,
            SeedVR2Adapter,
            read_png_dimensions,
        )
        from studio.domain.models import Asset, new_id

        src = repo.get_asset(asset_id)
        if not src:
            raise HTTPException(status_code=404, detail="Asset not found")
        adapter_sr = SeedVR2Adapter()
        ok, reason = adapter_sr.is_available()
        if not ok:
            raise HTTPException(
                status_code=503,
                detail={"code": "SEEDVR2_UNAVAILABLE", "message": reason},
            )
        src_path = safe_resolve(settings.assets_dir, src.relative_path)
        new_asset_id = new_id()
        rel_out = f"enhanced/{new_asset_id}.png"
        out_path = safe_resolve(settings.assets_dir, rel_out)
        try:
            with scheduler.acquire_heavy_slot(owner=f"seedvr2:{src.id[:8]}"):
                up = adapter_sr.upscale_image(
                    src_path,
                    out_path,
                    resolution=body.resolution,
                    softness=body.softness,
                    seed=body.seed,
                    quantize=body.quantize,
                    low_ram=body.low_ram,
                )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail={"code": "INVALID_UPSCALE_PARAMS", "message": str(exc)}) from exc

        out_w, out_h = read_png_dimensions(out_path)
        raw_bytes = out_path.read_bytes()
        enhanced = Asset(
            id=new_asset_id,
            project_id=src.project_id,
            character_id=src.character_id,
            job_id=src.job_id,
            parent_ids=[src.id],
            relative_path=rel_out,
            sha256=hashlib.sha256(raw_bytes).hexdigest(),
            byte_size=len(raw_bytes),
            width=out_w,
            height=out_h,
            prompt=src.prompt,
            negative_prompt=src.negative_prompt,
            seed=body.seed,
            model_id=SEEDVR2_MODEL_ID,
            model_revision=SEEDVR2_REVISION,
            params={
                "parent_asset_id": src.id,
                "source_size": [src.width, src.height],
                "resolution": body.resolution,
                "softness": body.softness,
                "quantize": body.quantize,
                "low_ram": body.low_ram,
                "duration_ms": up.duration_ms,
            },
            synthetic_label=src.synthetic_label,
            commercial_status=src.commercial_status,
            approved=False,
        )
        repo.create_asset(enhanced)
        return {"asset": enhanced.model_dump(mode="json"), "upscale": up.to_dict()}

    # MARK: - Phase 6.6B Audio & Voice Studio API
    @app.get("/audio/models", dependencies=[Depends(require_auth)])
    def list_audio_models() -> list[dict[str, Any]]:
        from studio.adapters.audio import (
            CHATTERBOX_LANGUAGES,
            CHATTERBOX_MODEL_ID,
            CHATTERBOX_REVISION,
            KOKORO_MODEL_ID,
            KOKORO_PRESETS,
            KOKORO_REVISION,
            ChatterboxMultilingualAdapter,
            KokoroAdapter,
        )

        k_ok, k_reason = KokoroAdapter().is_available()
        c_ok, c_reason = ChatterboxMultilingualAdapter().is_available()
        return [
            {
                "id": KOKORO_MODEL_ID,
                "name": "Kokoro 82M BF16",
                "revision": KOKORO_REVISION,
                "runtime": "mlx-audio",
                "license": "Apache-2.0",
                "commercial_status": "allowed",
                "languages": ["en"],
                "presets": list(KOKORO_PRESETS),
                "capabilities": ["text_to_speech", "preset_voice"],
                "installed": k_ok,
                "unavailable_reason": k_reason,
            },
            {
                "id": CHATTERBOX_MODEL_ID,
                "name": "Chatterbox Multilingual V3",
                "revision": CHATTERBOX_REVISION,
                "runtime": "mlx-audio",
                "license": "MIT",
                "commercial_status": "allowed",
                "languages": list(CHATTERBOX_LANGUAGES),
                "presets": [],
                "capabilities": ["text_to_speech", "multilingual_tts", "voice_cloning", "voice_conditioning"],
                "installed": c_ok,
                "unavailable_reason": c_reason,
            },
        ]

    @app.get("/voices", dependencies=[Depends(require_auth)])
    def list_voices(include_archived: bool = False) -> list[dict[str, Any]]:
        return repo.audio.list_voice_profiles(include_archived=include_archived)

    @app.post("/voices", dependencies=[Depends(require_auth)], status_code=201)
    def create_voice(body: CreateVoiceProfileRequest) -> dict[str, Any]:
        from studio.adapters.audio import CHATTERBOX_REVISION, KOKORO_MODEL_ID, KOKORO_REVISION

        if body.voice_type == "reference" and not body.consent_confirmed:
            raise HTTPException(
                status_code=400,
                detail={"code": "CONSENT_REQUIRED", "message": "Authorization declaration is required for reference voices."},
            )
        rev = KOKORO_REVISION if body.model_id == KOKORO_MODEL_ID else CHATTERBOX_REVISION
        data = body.model_dump()
        data["model_revision"] = rev
        # M4 restrictive default: custom reference voices are non-commercial unless explicitly permitted.
        if body.voice_type == "reference" and "commercial_allowed" not in body.model_fields_set:
            data["commercial_allowed"] = False
        return repo.audio.create_voice_profile(data)

    @app.put("/voices/{profile_id}", dependencies=[Depends(require_auth)])
    def update_voice(profile_id: str, body: UpdateVoiceProfileRequest) -> dict[str, Any]:
        patch = {k: v for k, v in body.model_dump().items() if v is not None and k != "change_note"}
        updated = repo.audio.update_voice_profile(profile_id, patch, change_note=body.change_note)
        if not updated:
            raise HTTPException(status_code=404, detail="Voice profile not found")
        return updated

    @app.get("/voices/{profile_id}/versions", dependencies=[Depends(require_auth)])
    def get_voice_versions(profile_id: str) -> list[dict[str, Any]]:
        if not repo.audio.get_voice_profile(profile_id):
            raise HTTPException(status_code=404, detail="Voice profile not found")
        return repo.audio.list_voice_versions(profile_id)

    @app.post("/voices/{profile_id}/reference", dependencies=[Depends(require_auth)])
    def attach_voice_reference(profile_id: str, body: dict[str, Any]) -> dict[str, Any]:
        """Copy an authorized local WAV/MP3 into managed audio storage and bind it to a voice profile."""
        import shutil as _shutil
        from studio.domain.models import new_id

        prof = repo.audio.get_voice_profile(profile_id)
        if not prof:
            raise HTTPException(status_code=404, detail="Voice profile not found")
        src_str = str(body.get("file_path") or "").strip()
        if not src_str:
            raise HTTPException(status_code=400, detail={"code": "PATH_REQUIRED", "message": "Reference audio file_path is required."})
        src = Path(src_str)
        if not src.exists() or not src.is_file():
            raise HTTPException(status_code=404, detail={"code": "FILE_MISSING", "message": "Reference audio file not found."})
        ext = src.suffix.lower()
        if ext not in (".wav", ".mp3"):
            raise HTTPException(status_code=400, detail={"code": "INVALID_FORMAT", "message": "Only WAV or MP3 reference audio is supported."})
        if src.stat().st_size > 50 * 1024 * 1024:
            raise HTTPException(status_code=400, detail={"code": "FILE_TOO_LARGE", "message": "Reference audio must be under 50 MB."})
        rel = f"audio/refs/{profile_id[:8]}_{new_id()[:8]}{ext}"
        dst = safe_resolve(settings.assets_dir, rel)
        dst.parent.mkdir(parents=True, exist_ok=True)
        _shutil.copy2(src, dst)
        updated = repo.audio.update_voice_profile(
            profile_id,
            {
                "reference_audio_path": rel,
                "voice_type": "reference",
                "consent_confirmed": bool(body.get("consent_confirmed", True)),
            },
            change_note=f"attached reference audio {src.name}",
        )
        return updated or prof

    @app.delete("/voices/{profile_id}", dependencies=[Depends(require_auth)])
    def delete_voice(profile_id: str) -> dict[str, Any]:
        try:
            ok = repo.audio.delete_voice_profile(profile_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=409,
                detail={"code": "PROFILE_IN_USE", "message": str(exc)},
            ) from exc
        if not ok:
            raise HTTPException(status_code=404, detail="Voice profile not found")
        return {"deleted": True, "id": profile_id}

    @app.get("/audio/assets", dependencies=[Depends(require_auth)])
    def list_audio_assets(project_id: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        return repo.audio.list_audio_assets(project_id=project_id, limit=limit)

    @app.get("/audio/assets/{asset_id}/file", dependencies=[Depends(require_auth)])
    def get_audio_asset_file(asset_id: str) -> FileResponse:
        a = repo.audio.get_audio_asset(asset_id)
        if not a:
            raise HTTPException(status_code=404, detail="Audio asset not found")
        path = safe_resolve(settings.assets_dir, a["relative_path"])
        if not path.exists():
            raise HTTPException(status_code=404, detail="Audio file missing on disk")
        media_type = "audio/mpeg" if a["format"] == "mp3" else "audio/wav"
        return FileResponse(str(path), media_type=media_type, filename=f"{asset_id}.{a['format']}")

    @app.post("/audio/assets/{asset_id}/export", dependencies=[Depends(require_auth)])
    def export_audio_asset(asset_id: str, fmt: Literal["wav", "mp3"] = "mp3", mode: Literal["internal", "commercial"] = "internal") -> FileResponse:
        from studio.audio.processor import convert_audio

        a = repo.audio.get_audio_asset(asset_id)
        if not a:
            raise HTTPException(status_code=404, detail="Audio asset not found")
        if mode == "commercial" and a["commercial_status"] != "allowed":
            raise HTTPException(status_code=403, detail={"code": "COMMERCIAL_EXPORT_BLOCKED"})
        src = safe_resolve(settings.assets_dir, a["relative_path"])
        if a["format"] == fmt:
            return FileResponse(str(src), media_type="audio/mpeg" if fmt == "mp3" else "audio/wav", filename=f"{asset_id}.{fmt}")
        out_rel = f"audio/exports/{asset_id}.{fmt}"
        out_path = safe_resolve(settings.assets_dir, out_rel)
        convert_audio(src, out_path, fmt=fmt)
        return FileResponse(str(out_path), media_type="audio/mpeg" if fmt == "mp3" else "audio/wav", filename=f"{asset_id}.{fmt}")

    @app.post("/audio/generate", dependencies=[Depends(require_auth)], status_code=201)
    def generate_audio(body: AudioGenerateRequest) -> dict[str, Any]:
        import hashlib
        from studio.adapters.audio import (
            CHATTERBOX_MODEL_ID,
            KOKORO_MODEL_ID,
            ChatterboxMultilingualAdapter,
            KokoroAdapter,
        )
        from studio.audio.processor import normalize_audio, probe_audio
        from studio.audio.segmenter import segment_text
        from studio.domain.models import new_id

        text = body.text.strip()
        if not text:
            raise HTTPException(status_code=400, detail={"code": "EMPTY_SCRIPT", "message": "Script text cannot be empty."})

        prof = repo.audio.get_voice_profile(body.voice_profile_id) if body.voice_profile_id else None
        if prof is None and body.character_id:
            prof = repo.audio.get_character_voice(body.character_id, language=body.language)
        model_id = body.model_id or (prof["model_id"] if prof else KOKORO_MODEL_ID)
        lang = body.language or (prof["language"] if prof else ("tr" if model_id == CHATTERBOX_MODEL_ID else "en"))
        if model_id == KOKORO_MODEL_ID and lang == "tr":
            raise HTTPException(
                status_code=400,
                detail={"code": "UNSUPPORTED_LANGUAGE", "message": "Kokoro does not support Turkish natively. Select Chatterbox Multilingual V3."},
            )

        aid = new_id()
        raw_rel = f"audio/{aid}_raw.wav"
        raw_path = safe_resolve(settings.assets_dir, raw_rel)
        raw_path.parent.mkdir(parents=True, exist_ok=True)
        final_rel = f"audio/{aid}.wav"
        final_path = safe_resolve(settings.assets_dir, final_rel)

        try:
            with scheduler.acquire_heavy_slot(owner=f"audio:{model_id}"):
                if model_id == KOKORO_MODEL_ID:
                    voice = body.preset_voice or (prof["preset_voice"] if prof else None) or "af_heart"
                    res = KokoroAdapter().synthesize(
                        text,
                        raw_path,
                        voice=voice,
                        speed=body.speed,
                        lang_code="b" if lang.startswith("en-gb") else "a",
                    )
                else:
                    ref_p = safe_resolve(settings.assets_dir, prof["reference_audio_path"]) if (prof and prof.get("reference_audio_path")) else None
                    res = ChatterboxMultilingualAdapter().synthesize(
                        text,
                        raw_path,
                        lang_code=lang,
                        exaggeration=body.exaggeration,
                        cfg_weight=body.cfg_weight,
                        temperature=body.temperature,
                        ref_audio=ref_p,
                    )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail={"code": "INVALID_AUDIO_REQUEST", "message": str(exc)}) from exc

        if body.normalize:
            normalize_audio(raw_path, final_path)
            raw_path.unlink(missing_ok=True)
        else:
            raw_path.rename(final_path)

        info = probe_audio(final_path)
        raw_bytes = final_path.read_bytes()
        comm = "allowed" if (prof is None or prof.get("commercial_allowed", True)) else "restricted"
        record = repo.audio.create_audio_asset(
            {
                "id": aid,
                "project_id": body.project_id or (prof["project_id"] if prof else None),
                "character_id": body.character_id or (prof["character_id"] if prof else None),
                "voice_profile_id": prof["id"] if prof else None,
                "voice_profile_version": prof["version"] if prof else None,
                "parent_ids": [],
                "relative_path": final_rel,
                "sha256": hashlib.sha256(raw_bytes).hexdigest(),
                "byte_size": len(raw_bytes),
                "duration_s": info["duration_s"],
                "sample_rate": info["sample_rate"],
                "channels": info["channels"],
                "format": "wav",
                "script_text": text,
                "normalized_text": None,
                "language": lang,
                "model_id": res.model_id,
                "model_revision": res.model_revision,
                "params": {
                    "segments": len(segment_text(text)),
                    "normalized": body.normalize,
                    "speed": body.speed,
                    "exaggeration": body.exaggeration,
                    "cfg_weight": body.cfg_weight,
                    "temperature": body.temperature,
                },
                "inference_s": res.inference_s,
                "rtf": res.rtf,
                "synthetic_label": True,
                "commercial_status": comm,
                "approved": False,
            }
        )
        events.publish("audio_asset_created", record)
        return record

    @app.post("/audio/dialogue", dependencies=[Depends(require_auth)], status_code=201)
    def generate_dialogue(body: AudioDialogueRequest) -> dict[str, Any]:
        import hashlib
        from studio.adapters.audio import KOKORO_MODEL_ID, ChatterboxMultilingualAdapter, KokoroAdapter
        from studio.audio.processor import concatenate_audio, normalize_audio, probe_audio
        from studio.domain.models import new_id

        if not body.segments:
            raise HTTPException(status_code=400, detail={"code": "EMPTY_DIALOGUE"})
        seg_paths: list[Path] = []
        seg_ids: list[str] = []
        total_inf = 0.0
        comm = "allowed"

        with scheduler.acquire_heavy_slot(owner="audio:dialogue"):
            for seg in body.segments:
                prof = repo.audio.get_voice_profile(seg.voice_profile_id)
                if not prof:
                    raise HTTPException(status_code=404, detail=f"Voice profile '{seg.voice_profile_id}' not found")
                if not prof.get("commercial_allowed", True):
                    comm = "restricted"
                sid = new_id()
                srel = f"audio/{sid}.wav"
                spath = safe_resolve(settings.assets_dir, srel)
                lang = seg.language or prof["language"]
                if prof["model_id"] == KOKORO_MODEL_ID:
                    res = KokoroAdapter().synthesize(seg.text, spath, voice=prof.get("preset_voice") or "af_heart", lang_code="a")
                else:
                    res = ChatterboxMultilingualAdapter().synthesize(seg.text, spath, lang_code=lang)
                total_inf += res.inference_s
                info = probe_audio(spath)
                b = spath.read_bytes()
                repo.audio.create_audio_asset(
                    {
                        "id": sid,
                        "project_id": body.project_id,
                        "voice_profile_id": prof["id"],
                        "voice_profile_version": prof["version"],
                        "relative_path": srel,
                        "sha256": hashlib.sha256(b).hexdigest(),
                        "byte_size": len(b),
                        "duration_s": info["duration_s"],
                        "sample_rate": info["sample_rate"],
                        "channels": info["channels"],
                        "format": "wav",
                        "script_text": f"[{seg.speaker}] {seg.text}",
                        "language": lang,
                        "model_id": res.model_id,
                        "model_revision": res.model_revision,
                        "inference_s": res.inference_s,
                        "rtf": res.rtf,
                        "commercial_status": "allowed" if prof.get("commercial_allowed", True) else "restricted",
                    }
                )
                seg_paths.append(spath)
                seg_ids.append(sid)

        did = new_id()
        concat_path = safe_resolve(settings.assets_dir, f"audio/{did}_concat.wav")
        final_rel = f"audio/{did}.wav"
        final_path = safe_resolve(settings.assets_dir, final_rel)
        concatenate_audio(seg_paths, concat_path, pause_s=body.segments[0].pause_s)
        if body.normalize:
            normalize_audio(concat_path, final_path)
            concat_path.unlink(missing_ok=True)
        else:
            concat_path.rename(final_path)
        info = probe_audio(final_path)
        raw_bytes = final_path.read_bytes()
        assembled = repo.audio.create_audio_asset(
            {
                "id": did,
                "project_id": body.project_id,
                "parent_ids": seg_ids,
                "relative_path": final_rel,
                "sha256": hashlib.sha256(raw_bytes).hexdigest(),
                "byte_size": len(raw_bytes),
                "duration_s": info["duration_s"],
                "sample_rate": info["sample_rate"],
                "channels": info["channels"],
                "format": "wav",
                "script_text": "\n".join(f"[{s.speaker}] {s.text}" for s in body.segments),
                "language": body.segments[0].language or "en",
                "model_id": "dialogue-assembled",
                "model_revision": "ffmpeg-9.1",
                "params": {"segment_ids": seg_ids, "normalized": body.normalize},
                "inference_s": round(total_inf, 4),
                "rtf": round(total_inf / max(info["duration_s"], 0.001), 4),
                "commercial_status": comm,
            }
        )
        return {"assembled": assembled, "segment_ids": seg_ids}

    # --- Phase 6.7B: LoRA Registry (Priority B) & Dataset Studio (Priority C) ---

    @app.get("/loras", dependencies=[Depends(require_auth)])
    def list_loras(include_archived: bool = False) -> list[dict[str, Any]]:
        return repo.lora.list_loras(include_archived=include_archived)

    @app.post("/loras", dependencies=[Depends(require_auth)], status_code=201)
    def register_lora(body: RegisterLoraRequest) -> dict[str, Any]:
        try:
            return repo.lora.register_lora(body.model_dump())
        except (ValueError, FileNotFoundError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/loras/{lora_id}", dependencies=[Depends(require_auth)])
    def get_lora(lora_id: str) -> dict[str, Any]:
        rec = repo.lora.get_lora(lora_id)
        if not rec:
            raise HTTPException(status_code=404, detail="LoRA adapter not found")
        return rec

    @app.patch("/loras/{lora_id}", dependencies=[Depends(require_auth)])
    def update_lora(lora_id: str, body: UpdateLoraRequest) -> dict[str, Any]:
        if not repo.lora.get_lora(lora_id):
            raise HTTPException(status_code=404, detail="LoRA adapter not found")
        if body.archived is not None:
            repo.lora.archive_lora(lora_id, body.archived)
        updated = repo.lora.update_lora_assignment(
            lora_id,
            character_id=body.character_id,
            project_id=body.project_id,
            recommended_strength=body.recommended_strength,
            trigger_tokens=body.trigger_tokens,
        )
        return updated  # type: ignore[return-value]

    @app.delete("/loras/{lora_id}", dependencies=[Depends(require_auth)])
    def delete_lora(lora_id: str) -> dict[str, Any]:
        try:
            ok = repo.lora.delete_lora(lora_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=409,
                detail={"code": "ADAPTER_IN_USE", "message": str(exc)},
            ) from exc
        if not ok:
            raise HTTPException(status_code=404, detail="LoRA adapter not found")
        return {"deleted": True, "id": lora_id}

    @app.get("/datasets", dependencies=[Depends(require_auth)])
    def list_datasets() -> list[dict[str, Any]]:
        return repo.lora.list_datasets()

    @app.post("/datasets", dependencies=[Depends(require_auth)], status_code=201)
    def create_dataset(body: CreateDatasetRequest) -> dict[str, Any]:
        return repo.lora.create_dataset(body.model_dump())

    @app.get("/datasets/{dataset_id}", dependencies=[Depends(require_auth)])
    def get_dataset(dataset_id: str) -> dict[str, Any]:
        ds = repo.lora.get_dataset(dataset_id)
        if not ds:
            raise HTTPException(status_code=404, detail="Dataset not found")
        return ds

    @app.get("/datasets/{dataset_id}/items", dependencies=[Depends(require_auth)])
    def list_dataset_items(dataset_id: str) -> list[dict[str, Any]]:
        if not repo.lora.get_dataset(dataset_id):
            raise HTTPException(status_code=404, detail="Dataset not found")
        return repo.lora.list_dataset_items(dataset_id)

    @app.post("/datasets/{dataset_id}/snapshot", dependencies=[Depends(require_auth)], status_code=201)
    def snapshot_dataset_version(dataset_id: str) -> dict[str, Any]:
        try:
            return repo.lora.snapshot_dataset_version(dataset_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/datasets/{dataset_id}/versions", dependencies=[Depends(require_auth)])
    def list_dataset_versions(dataset_id: str) -> list[dict[str, Any]]:
        if not repo.lora.get_dataset(dataset_id):
            raise HTTPException(status_code=404, detail="Dataset not found")
        return repo.lora.list_dataset_versions(dataset_id)

    @app.get("/datasets/{dataset_id}/training-manifest", dependencies=[Depends(require_auth)])
    def get_training_manifest(dataset_id: str, version: int | None = None) -> dict[str, Any]:
        if not repo.lora.get_dataset(dataset_id):
            raise HTTPException(status_code=404, detail="Dataset not found")
        try:
            items = repo.lora.export_training_manifest(dataset_id, version=version)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return {"dataset_id": dataset_id, "version": version, "train_item_count": len(items), "items": items}

    @app.get("/training/readiness", dependencies=[Depends(require_auth)])
    def get_training_readiness() -> dict[str, Any]:
        disk_free_gib = round(shutil.disk_usage(cfg.data_dir).free / (1024 ** 3), 2)
        mflux_train_bin = shutil.which("mflux-train") or str(Path.home() / ".local" / "bin" / "mflux-train")
        mflux_train_ok = Path(mflux_train_bin).exists()
        adapter_cached = any(Path.home().glob(".cache/huggingface/hub/models--ostris--zimage_turbo_training_adapter/snapshots/*"))
        min_reserve_gib = 30.0
        blockers: list[str] = []
        if not mflux_train_ok:
            blockers.append("mflux-train CLI not found")
        if not adapter_cached:
            blockers.append(
                "Z-Image-Turbo training requires uncached assistant LoRA "
                "ostris/zimage_turbo_training_adapter:zimage_turbo_training_adapter_v2.safetensors (324.4 MiB, Apache-2.0)"
            )
        if disk_free_gib < min_reserve_gib:
            blockers.append(f"Available disk ({disk_free_gib} GiB) below {min_reserve_gib} GiB reserve")
        return {
            "ready_zimage_turbo": len(blockers) == 0,
            "mflux_train_available": mflux_train_ok,
            "disk_free_gib": disk_free_gib,
            "min_disk_reserve_gib": min_reserve_gib,
            "zimage_assistant_adapter_cached": adapter_cached,
            "flux2_supports_model_path_without_assistant": True,
            "authorization_required_for_downloads": not adapter_cached,
            "pause_resume_supported": False,
            "blockers": blockers,
        }

    @app.post("/datasets/{dataset_id}/items", dependencies=[Depends(require_auth)], status_code=201)
    def add_dataset_item(dataset_id: str, body: AddDatasetItemRequest) -> dict[str, Any]:
        if not repo.lora.get_dataset(dataset_id):
            raise HTTPException(status_code=404, detail="Dataset not found")
        try:
            return repo.lora.add_dataset_item(dataset_id, body.model_dump())
        except (ValueError, FileNotFoundError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.patch("/datasets/{dataset_id}/items/{item_id}", dependencies=[Depends(require_auth)])
    def update_dataset_item(dataset_id: str, item_id: str, body: UpdateDatasetItemRequest) -> dict[str, Any]:
        try:
            updated = repo.lora.update_dataset_item(
                dataset_id,
                item_id,
                caption=body.caption,
                split=body.split,
                excluded=body.excluded,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if not updated:
            raise HTTPException(status_code=404, detail="Dataset item not found")
        return updated

    @app.get("/datasets/{dataset_id}/items/{item_id}/file", dependencies=[Depends(require_auth)])
    def get_dataset_item_file(dataset_id: str, item_id: str) -> FileResponse:
        item = repo.lora.get_dataset_item(dataset_id, item_id)
        if not item:
            raise HTTPException(status_code=404, detail="Dataset item not found")
        img_path = Path(item["image_path"])
        if not img_path.exists() or not img_path.is_file():
            raise HTTPException(status_code=404, detail="Image file missing on disk")
        ext = img_path.suffix.lower()
        media = {
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".webp": "image/webp",
        }.get(ext)
        if not media:
            raise HTTPException(status_code=400, detail="Unsupported image format")
        return FileResponse(str(img_path), media_type=media)

    @app.delete("/datasets/{dataset_id}/items/{item_id}", dependencies=[Depends(require_auth)])
    def delete_dataset_item(dataset_id: str, item_id: str) -> dict[str, Any]:
        if not repo.lora.delete_dataset_item(dataset_id, item_id):
            raise HTTPException(status_code=404, detail="Dataset item not found")
        return {"deleted": True, "id": item_id}

    @app.delete("/datasets/{dataset_id}", dependencies=[Depends(require_auth)])
    def delete_dataset(dataset_id: str) -> dict[str, Any]:
        try:
            ok = repo.lora.delete_dataset(dataset_id)
        except ValueError as exc:
            raise HTTPException(status_code=409, detail={"code": "DATASET_IN_USE", "message": str(exc)}) from exc
        if not ok:
            raise HTTPException(status_code=404, detail="Dataset not found")
        return {"deleted": True, "id": dataset_id}

    @app.post("/datasets/{dataset_id}/items/{item_id}/caption", dependencies=[Depends(require_auth)])
    def caption_dataset_item(dataset_id: str, item_id: str, body: CaptionDatasetItemRequest) -> dict[str, Any]:
        import subprocess
        import time as _time
        from studio.adapters.routing import resolve_cached_snapshot

        ds = repo.lora.get_dataset(dataset_id)
        if not ds:
            raise HTTPException(status_code=404, detail="Dataset not found")
        item = repo.lora.get_dataset_item(dataset_id, item_id)
        if not item:
            raise HTTPException(status_code=404, detail="Dataset item not found")
        img_path = Path(item["image_path"])
        if not img_path.exists():
            raise HTTPException(status_code=404, detail=f"Image file missing: {img_path}")
        vlm_model = repo.get_model("qwen2.5-vl-7b-4bit")
        if not vlm_model:
            raise HTTPException(status_code=503, detail="qwen2.5-vl-7b-4bit model not registered")
        snap = resolve_cached_snapshot(vlm_model.repo, vlm_model.revision)
        if snap is None:
            raise HTTPException(status_code=503, detail="qwen2.5-vl-7b-4bit snapshot not installed locally")
        trigger = (body.trigger_token or ds.get("trigger_token") or "").strip()
        prompt = (
            "Write a concise single-paragraph training caption describing the subject, "
            "appearance, outfit, pose, lighting, camera framing, and background of this image. "
            "Do not speculate about identity or add preamble."
        )
        if body.extra_instruction.strip():
            prompt += " " + body.extra_instruction.strip()
        from studio.adapters.sdk import _find_binary

        exe = _find_binary("mlx_vlm.generate") or str(Path.home() / ".local" / "bin" / "mlx_vlm.generate")
        cmd = [
            exe,
            "--model",
            str(snap),
            "--max-tokens",
            "140",
            "--temp",
            "0.2",
            "--image",
            str(img_path),
            "--prompt",
            prompt,
        ]
        t0 = _time.monotonic()
        with scheduler.acquire_heavy_slot(owner=f"vlm-caption:{item_id[:8]}"):
            proc = subprocess.run(cmd, shell=False, capture_output=True, text=True, timeout=180)
        elapsed_s = round(_time.monotonic() - t0, 2)
        if proc.returncode != 0:
            raise HTTPException(
                status_code=502,
                detail={"code": "VLM_CAPTION_FAILED", "message": (proc.stderr or proc.stdout)[-500:]},
            )
        raw = (proc.stdout or "").strip()
        # Strip mlx_vlm header/footer markers cleanly
        marker = "==========\n"
        if marker in raw:
            parts = raw.split(marker)
            raw = parts[1].strip() if len(parts) > 1 else parts[-1].strip()
        if "Prompt:" in raw and "\n\n" in raw:
            raw = raw.split("\n\n", 1)[-1].strip()
        caption_text = f"{trigger}, {raw}" if trigger and trigger not in raw else raw
        updated = repo.lora.update_dataset_item(dataset_id, item_id, caption=caption_text)
        return {
            "item": updated,
            "caption": caption_text,
            "model_id": vlm_model.id,
            "model_revision": vlm_model.revision,
            "inference_s": elapsed_s,
        }

    # --- Phase 6.5B: Deterministic Video Assembly Studio (Option C) ---

    @app.get("/video/projects", dependencies=[Depends(require_auth)])
    def list_video_projects() -> list[dict[str, Any]]:
        return repo.video.list_projects()

    @app.post("/video/projects", dependencies=[Depends(require_auth)], status_code=201)
    def create_video_project(body: CreateVideoProjectRequest) -> dict[str, Any]:
        return repo.video.create_project(body.model_dump())

    @app.get("/video/projects/{video_project_id}", dependencies=[Depends(require_auth)])
    def get_video_project(video_project_id: str) -> dict[str, Any]:
        rec = repo.video.get_project(video_project_id)
        if not rec:
            raise HTTPException(status_code=404, detail="Video project not found")
        return rec

    @app.post("/video/projects/{video_project_id}/render", dependencies=[Depends(require_auth)], status_code=201)
    def render_video_project(video_project_id: str) -> dict[str, Any]:
        from studio.domain.models import new_id
        from studio.video.assembler import VideoAssemblyError, assemble_video_project

        proj = repo.video.get_project(video_project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Video project not found")
        # Propagate restrictive commercial rights from project & every referenced asset
        comm_allowed = bool(proj["commercial_allowed"])
        resolved_scenes: list[dict[str, Any]] = []
        for sc in proj["scenes"]:
            if sc.get("asset_id"):
                a = repo.get_asset(sc["asset_id"])
                if not a:
                    raise HTTPException(status_code=404, detail=f"Scene asset '{sc['asset_id']}' not found")
                if a.commercial_status != CommercialStatus.ALLOWED:
                    comm_allowed = False
                img_path = safe_resolve(cfg.assets_dir, a.relative_path)
            else:
                img_path = Path(str(sc.get("image_path", "")))
            resolved_scenes.append({
                "image_path": str(img_path),
                "duration_s": float(sc.get("duration_s", 5.0)),
                "motion": str(sc.get("motion", "zoom_in")),
            })

        vo_path: Path | None = None
        if proj.get("voiceover_asset_id"):
            va = repo.audio.get_audio_asset(proj["voiceover_asset_id"])
            if not va:
                raise HTTPException(status_code=404, detail=f"Voiceover asset '{proj['voiceover_asset_id']}' not found")
            if va.get("commercial_status") != "allowed":
                comm_allowed = False
            vo_path = safe_resolve(cfg.assets_dir, va["relative_path"])

        bgm_path = Path(proj["bgm_path"]) if proj.get("bgm_path") else None
        if bgm_path and not bgm_path.exists():
            raise HTTPException(status_code=404, detail=f"BGM file not found: {bgm_path}")

        rid = new_id()
        rel_out = f"video/{rid}.mp4"
        out_path = safe_resolve(cfg.assets_dir, rel_out)
        try:
            meta = assemble_video_project(
                resolved_scenes,
                out_path,
                aspect=proj["aspect"],
                quality=proj["quality"],
                fps=proj["fps"],
                voiceover_path=vo_path,
                bgm_path=bgm_path,
                subtitles=proj.get("subtitles") or None,
            )
        except VideoAssemblyError as exc:
            raise HTTPException(status_code=400, detail={"code": exc.code, "message": exc.message}) from exc

        return repo.video.record_render({
            "id": rid,
            "video_project_id": video_project_id,
            "relative_path": rel_out,
            "sha256": meta["sha256"],
            "byte_size": meta["byte_size"],
            "width": meta["width"],
            "height": meta["height"],
            "duration_s": meta["duration_s"],
            "fps": meta["fps"],
            "video_codec": meta["video_codec"],
            "audio_codec": meta.get("audio_codec"),
            "render_s": meta["render_s"],
            "commercial_allowed": comm_allowed,
            "metadata": meta,
        })

    @app.get("/video/renders", dependencies=[Depends(require_auth)])
    def list_video_renders(video_project_id: str | None = None) -> list[dict[str, Any]]:
        return repo.video.list_renders(video_project_id=video_project_id)

    @app.get("/video/renders/{render_id}/export", dependencies=[Depends(require_auth)])
    def export_video_render(render_id: str, mode: str = "internal") -> FileResponse:
        renders = repo.video.list_renders()
        r = next((x for x in renders if x["id"] == render_id), None)
        if not r:
            raise HTTPException(status_code=404, detail="Video render not found")
        if mode == "commercial" and not r["commercial_allowed"]:
            raise HTTPException(
                status_code=403,
                detail={"code": "COMMERCIAL_EXPORT_BLOCKED", "message": "Source asset rights restrict commercial export."},
            )
        fp = safe_resolve(cfg.assets_dir, r["relative_path"])
        return FileResponse(fp, media_type="video/mp4", filename=f"mygent_{render_id[:8]}.mp4")

    @app.get("/events", dependencies=[Depends(require_auth)])
    async def event_stream(request: Request) -> StreamingResponse:
        sub = events.subscribe()
        _, queue = sub

        async def gen():
            try:
                yield "event: connected\ndata: {}\n\n"
                while True:
                    if await request.is_disconnected():
                        break
                    try:
                        evt = await asyncio.wait_for(queue.get(), timeout=15.0)
                        yield f"event: {evt['type']}\ndata: {json.dumps(evt['data'])}\n\n"
                    except asyncio.TimeoutError:
                        yield ": keepalive\n\n"
            finally:
                events.unsubscribe(sub)

        return StreamingResponse(gen(), media_type="text/event-stream")

    from studio.api.phase9_routes import register_phase9_routes

    register_phase9_routes(
        app,
        cfg=cfg,
        repo=repo,
        scheduler=scheduler,
        require_auth=require_auth,
    )

    return app
