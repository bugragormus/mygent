"""Phase 9 FastAPI routes: Character Creator, Product Studio, Campaign Orchestrator, and missing CRUD."""

from __future__ import annotations

import hashlib
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from studio.config import Settings
from studio.domain.models import CommercialStatus, GenerationRequest
from studio.production.campaign_packager import strip_qwen_think
from studio.scheduler.runner import AdmissionError, Scheduler
from studio.storage.assets import safe_resolve
from studio.storage.repository import Repository


# ---------- Pydantic Request Models (module scope for FastAPI + future annotations) ----------

class CharacterCandidatesRequest(BaseModel):
    prompt: str = Field(min_length=3, max_length=1500)
    count: int = Field(default=2, ge=1, le=4)
    model_id: str = "z-image-turbo-q4"
    width: int = Field(default=512, ge=256, le=1024)
    height: int = Field(default=512, ge=256, le=1024)
    steps: int = Field(default=6, ge=1, le=20)
    seed: int = Field(default=101, ge=0)
    character_id: str | None = None
    project_id: str | None = None


class ApproveIdentityRequest(BaseModel):
    asset_id: str


DEFAULT_CHARACTER_REF_VIEWS = [
    "left profile close-up portrait, soft natural light, clean neutral background",
    "right profile close-up portrait, soft natural light, clean neutral background",
    "back view close-up portrait showing hair and head silhouette, clean neutral background",
    "three-quarter left close-up portrait, soft studio lighting, neutral background",
    "three-quarter right close-up portrait, soft studio lighting, neutral background",
    "MEDIUM WAIST-UP SHOT camera pulled back showing head, torso, arms and hands facing front, casual neutral outfit, soft daylight, clean background",
    "MEDIUM WAIST-UP SHOT camera pulled back showing torso and arms, left profile, casual neutral outfit, soft daylight, clean background",
    "MEDIUM WAIST-UP SHOT camera pulled back showing torso and arms, right profile, casual neutral outfit, soft daylight, clean background",
    "MEDIUM WAIST-UP SHOT camera pulled back showing torso from behind, casual neutral outfit, soft daylight, clean background",
    "MEDIUM WAIST-UP SHOT camera pulled back, three-quarter left, casual neutral outfit, soft daylight, clean background",
    "MEDIUM WAIST-UP SHOT camera pulled back, three-quarter right, casual neutral outfit, soft daylight, clean background",
    "WIDE FULL-BODY STANDING SHOT from head to shoes, camera far back, generous headroom and floor visible, facing front, casual neutral outfit and simple sneakers, clean studio backdrop",
    "WIDE FULL-BODY STANDING SHOT from head to shoes, camera far back, floor visible, left profile, casual neutral outfit and simple sneakers, clean studio backdrop",
    "WIDE FULL-BODY STANDING SHOT from head to shoes, camera far back, floor visible, right profile, casual neutral outfit and simple sneakers, clean studio backdrop",
    "WIDE FULL-BODY STANDING SHOT from head to shoes, camera far back, floor visible, back view, casual neutral outfit and simple sneakers, clean studio backdrop",
]


class GenerateReferencesRequest(BaseModel):
    views: list[str] = Field(default_factory=lambda: list(DEFAULT_CHARACTER_REF_VIEWS))
    model_id: str = "flux2-klein-4b-q4"
    width: int = Field(default=512, ge=256, le=1024)
    height: int = Field(default=512, ge=256, le=1024)
    steps: int = Field(default=4, ge=1, le=20)
    seed: int = Field(default=202, ge=0)


class ReorderReferencesRequest(BaseModel):
    reference_asset_ids: list[str]


class AssignVoiceRequest(BaseModel):
    voice_profile_id: str | None = None


class CreateProductRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    category: str = ""
    brand_name: str = ""
    project_id: str | None = None
    reference_asset_ids: list[str] = Field(default_factory=list)
    is_synthetic: bool = False


class UpdateProductRequest(BaseModel):
    name: str | None = None
    description: str | None = None
    category: str | None = None
    brand_name: str | None = None
    project_id: str | None = None
    is_synthetic: bool | None = None


class ProductReferenceRequest(BaseModel):
    asset_id: str


class ProductLockRequest(BaseModel):
    locked: bool = True
    locked_reference_ids: list[str] | None = None


class ProductCandidatesRequest(BaseModel):
    prompt: str = Field(min_length=3, max_length=1500)
    count: int = Field(default=2, ge=1, le=4)
    model_id: str = "z-image-turbo-q4"
    width: int = Field(default=512, ge=256, le=1024)
    height: int = Field(default=512, ge=256, le=1024)
    steps: int = Field(default=6, ge=1, le=20)
    seed: int = Field(default=303, ge=0)


class CreateCampaignRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    brief: str = Field(min_length=3, max_length=2000)
    language: Literal["tr", "en"] = "tr"
    aspect: Literal["9:16", "1:1", "16:9"] = "9:16"
    scene_count: int = Field(default=3, ge=1, le=8)
    template_id: str = "tpl-unified-media-campaign"
    project_id: str | None = None
    character_id: str | None = None
    product_id: str | None = None
    voice_profile_id: str | None = None


class UpdateCampaignRequest(BaseModel):
    name: str | None = None
    brief: str | None = None
    language: Literal["tr", "en"] | None = None
    aspect: Literal["9:16", "1:1", "16:9"] | None = None
    scene_count: int | None = Field(default=None, ge=1, le=8)
    character_id: str | None = None
    product_id: str | None = None
    voice_profile_id: str | None = None
    ad_copy: str | None = None
    narration_script: str | None = None
    storyboard: list[dict[str, Any]] | None = None
    subtitles: list[dict[str, Any]] | None = None


class CampaignPlanRequest(BaseModel):
    model_id: str = "qwen3-4b-4bit"


class CampaignGenerateScenesRequest(BaseModel):
    model_id: str = "flux2-klein-4b-q4"
    width: int | None = Field(default=None, ge=256, le=1024)
    height: int | None = Field(default=None, ge=256, le=1024)
    steps: int = Field(default=4, ge=1, le=20)
    seed: int = Field(default=404, ge=0)


def _aspect_to_size(aspect: str) -> tuple[int, int]:
    """Return fast, 64px-aligned inference dimensions matching the campaign aspect ratio."""
    return {
        "9:16": (512, 896),
        "16:9": (896, 512),
        "1:1": (512, 512),
    }.get(aspect, (512, 512))


class CampaignQARequest(BaseModel):
    item_id: str
    status: Literal["passed", "uncertain", "inconsistent", "failed", "pending"] | None = None
    summary: str = ""
    run_vlm: bool = False


class CampaignNarrateRequest(BaseModel):
    script: str | None = None
    voice_profile_id: str | None = None
    model_id: str | None = None


class CampaignAssembleRequest(BaseModel):
    scene_duration_s: float = Field(default=3.0, ge=1.0, le=15.0)
    quality: Literal["720p", "1080p"] = "720p"


class CampaignApproveRequest(BaseModel):
    approved: bool = True
    commercial_export: bool = False


class RenameAssetRequest(BaseModel):
    prompt: str | None = None
    project_id: str | None = None


class UpdateVideoProjectRequest(BaseModel):
    name: str | None = None
    aspect: Literal["9:16", "1:1", "16:9"] | None = None
    quality: Literal["720p", "1080p"] | None = None
    fps: int | None = Field(default=None, ge=24, le=60)
    scenes: list[dict[str, Any]] | None = None
    voiceover_asset_id: str | None = None
    bgm_path: str | None = None
    subtitles: list[dict[str, Any]] | None = None


class RemoveAssignmentRequest(BaseModel):
    kind: Literal["characters", "agents", "assets"]
    target_id: str


_ACTIVE_CAMPAIGN_LOCK = __import__("threading").Lock()
_ACTIVE_CAMPAIGN_THREADS: dict[str, Any] = {}


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _capture_reference_snapshot(repo: Repository, campaign: dict[str, Any]) -> dict[str, Any]:
    snap: dict[str, Any] = {
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "product": None,
        "character": None,
    }
    if campaign.get("product_id"):
        prod = repo.products.get_product(campaign["product_id"])
        if prod:
            p_refs = list(prod["locked_reference_ids"] or prod["reference_asset_ids"])
            snap["product"] = {
                "id": prod["id"],
                "name": prod["name"],
                "is_locked": prod["is_locked"],
                "commercial_status": prod["commercial_status"],
                "references": [
                    {
                        "asset_id": rid,
                        "sha256": (a.sha256 if (a := repo.get_asset(rid)) else None),
                    }
                    for rid in p_refs
                ],
            }
    if campaign.get("character_id"):
        char = repo.get_character(campaign["character_id"])
        if char:
            snap["character"] = {
                "id": char.id,
                "name": char.name,
                "references": [
                    {
                        "asset_id": rid,
                        "sha256": (a.sha256 if (a := repo.get_asset(rid)) else None),
                    }
                    for rid in char.reference_asset_ids
                ],
            }
    return snap


def _invalidate_downstream(repo: Repository, campaign_id: str, reason: str) -> None:
    """Invalidate approvals, assembled video render, and exported ZIP when upstream assets change."""
    repo.campaigns.update_campaign(
        campaign_id,
        {
            "approval_state": {"approved": False, "invalidated_reason": reason, "invalidated_at": datetime.now(timezone.utc).isoformat()},
            "video_render_id": None,
            "package_path": None,
            "package_sha256": None,
            "status": "needs_review",
        },
    )


def register_phase9_routes(
    app: FastAPI,
    *,
    cfg: Settings,
    repo: Repository,
    scheduler: Scheduler,
    require_auth: Any,
) -> None:
    # ---------- P9.1: Character Creator ----------
    @app.post("/characters/generate-candidates", dependencies=[Depends(require_auth)], status_code=202)
    def generate_character_candidates(body: CharacterCandidatesRequest) -> dict[str, Any]:
        jobs: list[dict[str, Any]] = []
        for idx in range(body.count):
            req = GenerationRequest(
                model_id=body.model_id,
                prompt=f"{body.prompt.strip()}, clean head-and-shoulders studio portrait, neutral lighting, centered composition",
                width=body.width,
                height=body.height,
                steps=body.steps,
                seed=body.seed + idx,
                character_id=body.character_id,
                project_id=body.project_id,
            )
            try:
                job, _ = scheduler.enqueue_generation(req)
            except AdmissionError as exc:
                raise HTTPException(status_code=400, detail={"code": exc.code, "message": exc.message}) from exc
            jobs.append(job.model_dump(mode="json"))
        return {"jobs": jobs}

    @app.post("/characters/{character_id}/approve-identity", dependencies=[Depends(require_auth)])
    def approve_character_identity(character_id: str, body: ApproveIdentityRequest) -> dict[str, Any]:
        char = repo.get_character(character_id)
        if not char:
            raise HTTPException(status_code=404, detail="Character not found")
        if not repo.get_asset(body.asset_id):
            raise HTTPException(status_code=404, detail="Candidate asset not found")
        refs = [body.asset_id] + [r for r in char.reference_asset_ids if r != body.asset_id]
        updated = repo.update_character(
            character_id,
            {"reference_asset_ids": refs},
            change_note=f"approved identity {body.asset_id[:8]}",
        )
        with repo._lock, repo.conn:
            repo.conn.execute(
                "UPDATE characters SET primary_reference_id=? WHERE id=?",
                (body.asset_id, character_id),
            )
        assert updated is not None
        out = updated.model_dump(mode="json")
        out["primary_reference_id"] = body.asset_id
        return out

    @app.post("/characters/{character_id}/generate-references", dependencies=[Depends(require_auth)], status_code=202)
    def generate_character_references(character_id: str, body: GenerateReferencesRequest) -> dict[str, Any]:
        char = repo.get_character(character_id)
        if not char:
            raise HTTPException(status_code=404, detail="Character not found")
        if not char.reference_asset_ids:
            raise HTTPException(
                status_code=400,
                detail={"code": "IDENTITY_NOT_APPROVED", "message": "Approve a primary portrait before generating reference views."},
            )
        primary = char.reference_asset_ids[0]
        jobs: list[dict[str, Any]] = []
        for idx, view_desc in enumerate(body.views[:16]):
            low_v = view_desc.lower()
            is_wide = any(k in low_v for k in ("full-body", "full body", "waist-up", "medium shot", "standing shot"))
            gen_w, gen_h = (512, 896) if is_wide else (body.width, body.height)
            if is_wide:
                full_prompt = f"{view_desc}. Depict the same fictional person ({char.appearance}). {char.style}".strip()
            else:
                full_prompt = f"Same fictional person ({char.appearance}), {view_desc}. {char.style}".strip()
            req = GenerationRequest(
                model_id=body.model_id,
                prompt=full_prompt,
                width=gen_w,
                height=gen_h,
                steps=body.steps,
                seed=body.seed + idx,
                character_id=character_id,
                reference_asset_ids=[primary],
            )
            try:
                job, _ = scheduler.enqueue_generation(req)
            except AdmissionError as exc:
                raise HTTPException(status_code=400, detail={"code": exc.code, "message": exc.message}) from exc
            jobs.append(job.model_dump(mode="json"))
        return {"primary_reference_id": primary, "jobs": jobs}

    @app.delete("/characters/{character_id}/references/{asset_id}", dependencies=[Depends(require_auth)])
    def remove_character_reference(character_id: str, asset_id: str) -> dict[str, Any]:
        char = repo.get_character(character_id)
        if not char:
            raise HTTPException(status_code=404, detail="Character not found")
        refs = [r for r in char.reference_asset_ids if r != asset_id]
        updated = repo.update_character(
            character_id,
            {"reference_asset_ids": refs},
            change_note=f"removed reference {asset_id[:8]}",
        )
        assert updated is not None
        return updated.model_dump(mode="json")

    @app.put("/characters/{character_id}/references/order", dependencies=[Depends(require_auth)])
    def reorder_character_references(character_id: str, body: ReorderReferencesRequest) -> dict[str, Any]:
        char = repo.get_character(character_id)
        if not char:
            raise HTTPException(status_code=404, detail="Character not found")
        valid_set = set(char.reference_asset_ids)
        ordered = [rid for rid in body.reference_asset_ids if rid in valid_set]
        for rid in char.reference_asset_ids:
            if rid not in ordered:
                ordered.append(rid)
        updated = repo.update_character(
            character_id,
            {"reference_asset_ids": ordered},
            change_note="reordered references",
        )
        with repo._lock, repo.conn:
            repo.conn.execute(
                "UPDATE characters SET primary_reference_id=? WHERE id=?",
                (ordered[0] if ordered else None, character_id),
            )
        assert updated is not None
        return updated.model_dump(mode="json")

    @app.get("/characters/{character_id}/voice", dependencies=[Depends(require_auth)])
    def get_character_voice_binding(character_id: str) -> dict[str, Any]:
        char = repo.get_character(character_id)
        if not char:
            raise HTTPException(status_code=404, detail="Character not found")
        row = repo.conn.execute(
            "SELECT voice_profile_id FROM characters WHERE id=?",
            (character_id,),
        ).fetchone()
        vid = row["voice_profile_id"] if row else None
        prof = repo.audio.get_voice_profile(vid) if vid else None
        return {"character_id": character_id, "voice_profile_id": vid, "voice_profile": prof}

    @app.put("/characters/{character_id}/voice", dependencies=[Depends(require_auth)])
    def assign_character_voice(character_id: str, body: AssignVoiceRequest) -> dict[str, Any]:
        char = repo.get_character(character_id)
        if not char:
            raise HTTPException(status_code=404, detail="Character not found")
        if body.voice_profile_id and not repo.audio.get_voice_profile(body.voice_profile_id):
            raise HTTPException(status_code=404, detail="Voice profile not found")
        with repo._lock, repo.conn:
            repo.conn.execute(
                "UPDATE characters SET voice_profile_id=? WHERE id=?",
                (body.voice_profile_id, character_id),
            )
        out = char.model_dump(mode="json")
        out["voice_profile_id"] = body.voice_profile_id
        return out

    # ---------- P9.2: Product Studio ----------
    @app.get("/products", dependencies=[Depends(require_auth)])
    def list_products(project_id: str | None = Query(default=None)) -> list[dict[str, Any]]:
        return repo.products.list_products(project_id=project_id)

    @app.post("/products", dependencies=[Depends(require_auth)], status_code=201)
    def create_product(body: CreateProductRequest) -> dict[str, Any]:
        if body.project_id and not repo.projects.get_project(body.project_id):
            raise HTTPException(status_code=404, detail="Project not found")
        status = "allowed" if body.is_synthetic else "restricted"
        if body.reference_asset_ids:
            for rid in body.reference_asset_ids:
                a = repo.get_asset(rid)
                if not a:
                    raise HTTPException(status_code=404, detail=f"Reference asset {rid} not found")
                if a.commercial_status != CommercialStatus.ALLOWED:
                    status = "restricted"
        return repo.products.create_product(
            name=body.name,
            description=body.description,
            category=body.category,
            brand_name=body.brand_name,
            project_id=body.project_id,
            reference_asset_ids=body.reference_asset_ids,
            is_synthetic=body.is_synthetic,
            commercial_status=status,
        )

    @app.get("/products/{product_id}", dependencies=[Depends(require_auth)])
    def get_product(product_id: str) -> dict[str, Any]:
        p = repo.products.get_product(product_id)
        if not p:
            raise HTTPException(status_code=404, detail="Product not found")
        return p

    @app.put("/products/{product_id}", dependencies=[Depends(require_auth)])
    def update_product(product_id: str, body: UpdateProductRequest) -> dict[str, Any]:
        updated = repo.products.update_product(product_id, body.model_dump(exclude_none=True))
        if not updated:
            raise HTTPException(status_code=404, detail="Product not found")
        return updated

    @app.post("/products/{product_id}/duplicate", dependencies=[Depends(require_auth)], status_code=201)
    def duplicate_product(product_id: str) -> dict[str, Any]:
        dup = repo.products.duplicate_product(product_id)
        if not dup:
            raise HTTPException(status_code=404, detail="Product not found")
        return dup

    @app.delete("/products/{product_id}", dependencies=[Depends(require_auth)])
    def delete_product(product_id: str) -> dict[str, Any]:
        if not repo.products.delete_product(product_id):
            raise HTTPException(status_code=404, detail="Product not found")
        return {"deleted": True, "id": product_id}

    @app.post("/products/{product_id}/generate-candidates", dependencies=[Depends(require_auth)], status_code=202)
    def generate_product_candidates(product_id: str, body: ProductCandidatesRequest) -> dict[str, Any]:
        p = repo.products.get_product(product_id)
        if not p:
            raise HTTPException(status_code=404, detail="Product not found")
        jobs: list[dict[str, Any]] = []
        for idx in range(body.count):
            req = GenerationRequest(
                model_id=body.model_id,
                prompt=f"{body.prompt.strip()}, clean commercial product photography, isolated hero object, studio lighting",
                width=body.width,
                height=body.height,
                steps=body.steps,
                seed=body.seed + idx,
                project_id=p["project_id"],
            )
            try:
                job, _ = scheduler.enqueue_generation(req)
            except AdmissionError as exc:
                raise HTTPException(status_code=400, detail={"code": exc.code, "message": exc.message}) from exc
            jobs.append(job.model_dump(mode="json"))
        return {"jobs": jobs}

    @app.post("/products/{product_id}/references", dependencies=[Depends(require_auth)])
    def add_product_reference(product_id: str, body: ProductReferenceRequest) -> dict[str, Any]:
        p = repo.products.get_product(product_id)
        if not p:
            raise HTTPException(status_code=404, detail="Product not found")
        asset = repo.get_asset(body.asset_id)
        if not asset:
            raise HTTPException(status_code=404, detail="Asset not found")
        refs = list(p["reference_asset_ids"])
        if body.asset_id not in refs:
            refs.append(body.asset_id)
        status = p["commercial_status"]
        if asset.commercial_status != CommercialStatus.ALLOWED:
            status = "restricted"
        updated = repo.products.update_product(
            product_id,
            {"reference_asset_ids": refs, "commercial_status": status},
        )
        assert updated is not None
        return updated

    @app.delete("/products/{product_id}/references/{asset_id}", dependencies=[Depends(require_auth)])
    def remove_product_reference(product_id: str, asset_id: str) -> dict[str, Any]:
        p = repo.products.get_product(product_id)
        if not p:
            raise HTTPException(status_code=404, detail="Product not found")
        refs = [r for r in p["reference_asset_ids"] if r != asset_id]
        locked = [r for r in p["locked_reference_ids"] if r != asset_id]
        updated = repo.products.update_product(
            product_id,
            {
                "reference_asset_ids": refs,
                "locked_reference_ids": locked,
                "is_locked": bool(locked) and p["is_locked"],
            },
        )
        assert updated is not None
        return updated

    @app.put("/products/{product_id}/lock", dependencies=[Depends(require_auth)])
    def lock_product_references(product_id: str, body: ProductLockRequest) -> dict[str, Any]:
        p = repo.products.get_product(product_id)
        if not p:
            raise HTTPException(status_code=404, detail="Product not found")
        if body.locked:
            chosen = body.locked_reference_ids if body.locked_reference_ids is not None else p["reference_asset_ids"]
            if not chosen:
                raise HTTPException(
                    status_code=400,
                    detail={"code": "NO_PRODUCT_REFERENCES", "message": "Add at least one product reference before locking."},
                )
            updated = repo.products.update_product(
                product_id,
                {"is_locked": True, "locked_reference_ids": list(chosen[:4])},
            )
        else:
            updated = repo.products.update_product(
                product_id,
                {"is_locked": False, "locked_reference_ids": []},
            )
        assert updated is not None
        return updated

    # ---------- P9.4: Campaign Orchestrator ----------
    @app.get("/campaigns", dependencies=[Depends(require_auth)])
    def list_campaigns(project_id: str | None = Query(default=None)) -> list[dict[str, Any]]:
        return repo.campaigns.list_campaigns(project_id=project_id)

    @app.post("/campaigns", dependencies=[Depends(require_auth)], status_code=201)
    def create_campaign(body: CreateCampaignRequest) -> dict[str, Any]:
        created = repo.campaigns.create_campaign(**body.model_dump())
        snap = _capture_reference_snapshot(repo, created)
        updated = repo.campaigns.update_campaign(created["id"], {"reference_snapshot": snap})
        assert updated is not None
        return updated

    @app.get("/campaigns/{campaign_id}", dependencies=[Depends(require_auth)])
    def get_campaign(campaign_id: str) -> dict[str, Any]:
        c = repo.campaigns.get_campaign(campaign_id)
        if not c:
            raise HTTPException(status_code=404, detail="Campaign not found")
        return c

    @app.put("/campaigns/{campaign_id}", dependencies=[Depends(require_auth)])
    def update_campaign(campaign_id: str, body: UpdateCampaignRequest) -> dict[str, Any]:
        updated = repo.campaigns.update_campaign(campaign_id, body.model_dump(exclude_none=True))
        if not updated:
            raise HTTPException(status_code=404, detail="Campaign not found")
        return updated

    @app.post("/campaigns/{campaign_id}/duplicate", dependencies=[Depends(require_auth)], status_code=201)
    def duplicate_campaign(campaign_id: str) -> dict[str, Any]:
        dup = repo.campaigns.duplicate_campaign(campaign_id)
        if not dup:
            raise HTTPException(status_code=404, detail="Campaign not found")
        return dup

    @app.delete("/campaigns/{campaign_id}", dependencies=[Depends(require_auth)])
    def delete_campaign(campaign_id: str) -> dict[str, Any]:
        if not repo.campaigns.delete_campaign(campaign_id):
            raise HTTPException(status_code=404, detail="Campaign not found")
        return {"deleted": True, "id": campaign_id}

    @app.post("/campaigns/{campaign_id}/plan", dependencies=[Depends(require_auth)])
    def plan_campaign(campaign_id: str, body: CampaignPlanRequest) -> dict[str, Any]:
        c = repo.campaigns.get_campaign(campaign_id)
        if not c:
            raise HTTPException(status_code=404, detail="Campaign not found")
        prod = repo.products.get_product(c["product_id"]) if c["product_id"] else None
        char = repo.get_character(c["character_id"]) if c["character_id"] else None
        lang_name = "Turkish" if c["language"] == "tr" else "English"
        prompt = (
            f"Create a concise {c['scene_count']}-scene advertising storyboard and narration script in {lang_name}.\n"
            f"Brief: {c['brief']}\n"
            f"Product: {prod['name'] + ' - ' + prod['description'] if prod else 'none'}\n"
            f"Character: {char.name + ' - ' + char.appearance if char else 'none'}\n"
            "IMPORTANT: Do NOT use a plain white studio background or copy an isolated packshot background. "
            "Every single scene must depict a distinct, realistic, editorial real-world environment with natural lighting and cohesive mood. "
            "Respect physical product reality: NEVER pour, drink, or mix non-beverage products (perfume, skincare, cosmetics, electronics, lamps) into cups, mugs, glasses, or food. "
            "For perfume/fragrance, show the bottle held gently, sprayed lightly in the air/wrist, or resting elegantly on stone/wood/fabric.\n"
            "Return STRICT JSON with keys: scenes (list of {scene_index, visual_prompt, caption}), ad_copy, narration_script."
        )
        model = repo.get_model(body.model_id)
        if not model:
            raise HTTPException(status_code=404, detail={"code": "MODEL_NOT_FOUND", "message": f"Planner model '{body.model_id}' not found."})
        from studio.adapters.mlx_agents import MlxLmPlanner
        planner = MlxLmPlanner(
            model=model.repo,
            revision=model.revision,
            acquire_slot=scheduler.acquire_heavy_slot,
        )
        try:
            raw_text = planner.generate_text(prompt, max_tokens=600, temp=0.2)
            cleaned = strip_qwen_think(raw_text)
        except Exception as exc:
            # Explicit failure — never fabricate a fake LLM plan silently
            raise HTTPException(
                status_code=503,
                detail={"code": "PLANNER_UNAVAILABLE", "message": f"Local planner failed: {exc}"},
            ) from exc
        scenes: list[dict[str, Any]] = []
        ad_copy = cleaned
        narration = cleaned
        try:
            start = cleaned.find("{")
            end = cleaned.rfind("}")
            if start >= 0 and end > start:
                parsed = json.loads(cleaned[start : end + 1])
                if isinstance(parsed.get("scenes"), list):
                    scenes = parsed["scenes"][: c["scene_count"]]
                if parsed.get("ad_copy"):
                    ad_copy = str(parsed["ad_copy"])
                if parsed.get("narration_script"):
                    narration = str(parsed["narration_script"])
        except Exception:
            pass
        if not scenes:
            scenes = [
                {
                    "scene_index": i,
                    "visual_prompt": f"{c['brief']}. Scene {i + 1}. {prod['name'] if prod else ''}".strip(),
                    "caption": ad_copy[:80],
                }
                for i in range(c["scene_count"])
            ]
        updated = repo.campaigns.update_campaign(
            campaign_id,
            {
                "storyboard": scenes,
                "ad_copy": ad_copy,
                "narration_script": narration,
                "current_stage": "storyboard",
                "status": "planned",
            },
        )
        assert updated is not None
        return updated

    @app.post("/campaigns/{campaign_id}/generate-scenes", dependencies=[Depends(require_auth)], status_code=202)
    def generate_campaign_scenes(campaign_id: str, body: CampaignGenerateScenesRequest) -> dict[str, Any]:
        c = repo.campaigns.get_campaign(campaign_id)
        if not c:
            raise HTTPException(status_code=404, detail="Campaign not found")
        # Always consume the IMMUTABLE reference snapshot (capture once if absent)
        snap = c.get("reference_snapshot") or {}
        if not snap.get("captured_at"):
            snap = _capture_reference_snapshot(repo, c)
        refs: list[str] = []
        if snap.get("product") and snap["product"].get("references"):
            for r in snap["product"]["references"]:
                rid = r.get("asset_id")
                if rid and rid not in refs:
                    refs.append(rid)
        if snap.get("character") and snap["character"].get("references"):
            for r in snap["character"]["references"]:
                rid = r.get("asset_id")
                if rid and rid not in refs:
                    refs.append(rid)
        refs = refs[:4]
        if refs:
            model = repo.get_model(body.model_id)
            if not model or "image-edit" not in model.capabilities:
                raise HTTPException(
                    status_code=400,
                    detail={"code": "REFERENCE_MODEL_REQUIRED", "message": "Locked product/character references require flux2-klein-4b-q4."},
                )
        scenes = c["storyboard"] or [
            {"scene_index": i, "visual_prompt": f"{c['brief']}, scene {i + 1}"}
            for i in range(c["scene_count"])
        ]
        # Replace scene items and link each job via workflow_run_id so runner attaches completed asset_id
        repo.campaigns.clear_items_of_kind(campaign_id, "image")
        _invalidate_downstream(repo, campaign_id, "scene_regeneration")
        jobs: list[dict[str, Any]] = []
        created_items: list[dict[str, Any]] = []
        default_w, default_h = _aspect_to_size(c.get("aspect", "9:16"))
        gen_w = body.width if body.width is not None else default_w
        gen_h = body.height if body.height is not None else default_h
        for idx, sc in enumerate(scenes):
            prompt = str(sc.get("visual_prompt") or c["brief"])
            item = repo.campaigns.add_item(
                campaign_id,
                kind="image",
                scene_index=idx,
                asset_id=None,
                prompt=prompt,
                qa_status="pending",
            )
            created_items.append(item)
            req = GenerationRequest(
                model_id=body.model_id,
                prompt=prompt,
                width=gen_w,
                height=gen_h,
                steps=body.steps,
                seed=body.seed + idx,
                project_id=c["project_id"],
                character_id=c["character_id"],
                product_id=c["product_id"],
                campaign_id=campaign_id,
                campaign_item_id=item["id"],
                reference_asset_ids=refs,
            )
            try:
                job, _ = scheduler.enqueue_generation(req)
            except AdmissionError as exc:
                raise HTTPException(status_code=400, detail={"code": exc.code, "message": exc.message}) from exc
            jobs.append(job.model_dump(mode="json"))
        repo.campaigns.update_campaign(
            campaign_id,
            {"current_stage": "images", "status": "running", "cancel_requested": 0, "reference_snapshot": snap},
        )
        return {"campaign_id": campaign_id, "reference_asset_ids": refs, "reference_snapshot": snap, "items": created_items, "jobs": jobs}

    @app.post("/campaigns/{campaign_id}/items/{item_id}/regenerate", dependencies=[Depends(require_auth)], status_code=202)
    def regenerate_campaign_item(campaign_id: str, item_id: str, body: CampaignGenerateScenesRequest) -> dict[str, Any]:
        """Per-scene regeneration using immutable reference snapshot with bounded retry limit (max 3)."""
        MAX_ITEM_RETRIES = 3
        c = repo.campaigns.get_campaign(campaign_id)
        if not c:
            raise HTTPException(status_code=404, detail="Campaign not found")
        target = next((i for i in c["items"] if i["id"] == item_id), None)
        if not target:
            raise HTTPException(status_code=404, detail="Campaign item not found")
        meta = dict(target.get("metadata") or {})
        retries = int(meta.get("retries", 0))
        if retries >= MAX_ITEM_RETRIES:
            raise HTTPException(
                status_code=409,
                detail={"code": "RETRY_LIMIT_EXCEEDED", "message": f"Scene already reached maximum {MAX_ITEM_RETRIES} regeneration attempts."},
            )
        snap = c.get("reference_snapshot") or {}
        refs: list[str] = []
        for section in ("product", "character"):
            info = snap.get(section) or {}
            for r in info.get("references") or []:
                rid = r.get("asset_id")
                if rid and rid not in refs:
                    refs.append(rid)
        refs = refs[:4]
        if refs:
            model = repo.get_model(body.model_id)
            if not model or "image-edit" not in model.capabilities:
                raise HTTPException(
                    status_code=400,
                    detail={"code": "REFERENCE_MODEL_REQUIRED", "message": "Locked references require flux2-klein-4b-q4."},
                )
        retries += 1
        meta["retries"] = retries
        repo.campaigns.update_item(
            item_id,
            {"asset_id": None, "qa_status": "pending", "qa_summary": f"Regeneration attempt {retries}/{MAX_ITEM_RETRIES}", "metadata": meta},
        )
        _invalidate_downstream(repo, campaign_id, f"scene_regenerated_{item_id[:8]}")
        default_w, default_h = _aspect_to_size(c.get("aspect", "9:16"))
        gen_w = body.width if body.width is not None else default_w
        gen_h = body.height if body.height is not None else default_h
        req = GenerationRequest(
            model_id=body.model_id,
            prompt=target["prompt"] or c["brief"],
            width=gen_w,
            height=gen_h,
            steps=body.steps,
            seed=body.seed + target["scene_index"] + retries * 100,
            project_id=c["project_id"],
            character_id=c["character_id"],
            product_id=c["product_id"],
            campaign_id=campaign_id,
            campaign_item_id=item_id,
            reference_asset_ids=refs,
        )
        try:
            job, _ = scheduler.enqueue_generation(req)
        except AdmissionError as exc:
            raise HTTPException(status_code=400, detail={"code": exc.code, "message": exc.message}) from exc
        return {"campaign_id": campaign_id, "item_id": item_id, "retries": retries, "max_retries": MAX_ITEM_RETRIES, "reference_asset_ids": refs, "job": job.model_dump(mode="json")}

    @app.post("/campaigns/{campaign_id}/cancel", dependencies=[Depends(require_auth)])
    def cancel_campaign(campaign_id: str) -> dict[str, Any]:
        c = repo.campaigns.get_campaign(campaign_id)
        if not c:
            raise HTTPException(status_code=404, detail="Campaign not found")
        cancelled_jobs: list[str] = []
        for job in repo.list_jobs(limit=200):
            if (job.request or {}).get("campaign_id") == campaign_id:
                if job.status.value in ("queued", "running"):
                    scheduler.cancel_job(job.id)
                    cancelled_jobs.append(job.id)
        updated = repo.campaigns.update_campaign(
            campaign_id,
            {"status": "cancelled", "cancel_requested": 1},
        )
        assert updated is not None
        updated["cancelled_job_ids"] = cancelled_jobs
        return updated

    @app.post("/campaigns/{campaign_id}/resume", dependencies=[Depends(require_auth)])
    def resume_campaign(campaign_id: str) -> dict[str, Any]:
        c = repo.campaigns.get_campaign(campaign_id)
        if not c:
            raise HTTPException(status_code=404, detail="Campaign not found")
        if c["status"] not in ("cancelled", "paused", "failed", "needs_review"):
            return c
        updated = repo.campaigns.update_campaign(
            campaign_id,
            {"status": "planned", "cancel_requested": 0},
        )
        assert updated is not None
        return updated

    @app.post("/campaigns/{campaign_id}/advance", dependencies=[Depends(require_auth)])
    def advance_campaign(campaign_id: str) -> dict[str, Any]:
        """Auto-progression state machine with mandatory human review/approval checkpoints."""
        c = repo.campaigns.get_campaign(campaign_id)
        if not c:
            raise HTTPException(status_code=404, detail="Campaign not found")
        if c.get("cancel_requested"):
            raise HTTPException(status_code=409, detail={"code": "CAMPAIGN_CANCELLED", "message": "Campaign is cancelled. Resume before advancing."})
        items = c["items"]
        images = [i for i in items if i["kind"] in ("image", "enhanced_image") and i["asset_id"]]
        needs_human = [i for i in items if i["qa_status"] in ("uncertain", "inconsistent")]
        if needs_human:
            next_stage, next_status = "qa_review", "awaiting_human_review"
        elif not c["storyboard"] and len(images) < c["scene_count"]:
            next_stage, next_status = "storyboard", "planned"
        elif len(images) < c["scene_count"]:
            next_stage, next_status = "images", "running"
        elif any(i["qa_status"] != "passed" for i in images):
            next_stage, next_status = "qa_review", "awaiting_human_review"
        elif not c["audio_asset_id"]:
            next_stage, next_status = "narration", "running"
        elif not c["video_render_id"]:
            next_stage, next_status = "video_assembly", "running"
        elif not c["approval_state"].get("approved"):
            next_stage, next_status = "approval", "awaiting_approval"
        else:
            next_stage, next_status = "export", "ready_to_export"
        updated = repo.campaigns.update_campaign(
            campaign_id,
            {"current_stage": next_stage, "status": next_status},
        )
        assert updated is not None
        return updated

    @app.post("/campaigns/{campaign_id}/qa", dependencies=[Depends(require_auth)])
    def update_campaign_qa(campaign_id: str, body: CampaignQARequest) -> dict[str, Any]:
        c = repo.campaigns.get_campaign(campaign_id)
        if not c:
            raise HTTPException(status_code=404, detail="Campaign not found")
        target = next((i for i in c["items"] if i["id"] == body.item_id), None)
        if not target:
            raise HTTPException(status_code=404, detail="Campaign item not found")
        new_status = body.status
        new_summary = body.summary
        if body.run_vlm:
            if not target.get("asset_id"):
                raise HTTPException(status_code=400, detail={"code": "ASSET_MISSING", "message": "Scene item has no generated asset yet."})
            asset = repo.get_asset(target["asset_id"])
            if not asset:
                raise HTTPException(status_code=404, detail="Scene asset not found")
            # Gather immutable reference snapshot images for true reference-based VLM QA
            ref_paths: list[Path] = []
            snap = c.get("reference_snapshot") or {}
            for section in ("product", "character"):
                info = snap.get(section) or {}
                for r in info.get("references") or []:
                    ra = repo.get_asset(r.get("asset_id") or "")
                    if ra:
                        rp = safe_resolve(cfg.assets_dir, ra.relative_path)
                        if rp.exists():
                            ref_paths.append(rp)
            from studio.adapters.mlx_agents import MlxVlmReviewer
            from studio.agents.roles import ShotSpec
            reviewer = MlxVlmReviewer(assets_dir=cfg.assets_dir, acquire_slot=scheduler.acquire_heavy_slot)
            shot = ShotSpec(
                index=int(target["scene_index"]) + 1,
                title=f"Scene {target['scene_index'] + 1}",
                composition="campaign scene",
                lighting="studio",
                prompt=target["prompt"],
            )
            try:
                rev = reviewer.evaluate(
                    c["brief"],
                    shot,
                    asset,
                    character=repo.get_character(c["character_id"]) if c.get("character_id") else None,
                    reference_image_paths=ref_paths or None,
                )
            except Exception as exc:
                raise HTTPException(status_code=503, detail={"code": "VLM_UNAVAILABLE", "message": f"VLM QA failed: {exc}"}) from exc
            if rev.verdict.value == "pass":
                new_status = "passed"
            elif rev.verdict.value == "retry":
                new_status = "inconsistent"
            else:
                new_status = "uncertain"
            new_summary = "; ".join(rev.issues) if rev.issues else ("; ".join(rev.evidence) or rev.verdict.value)
        if new_status is None:
            raise HTTPException(status_code=400, detail={"code": "STATUS_REQUIRED", "message": "Provide status or set run_vlm=true."})
        updated = repo.campaigns.update_item(
            body.item_id,
            {"qa_status": new_status, "qa_summary": new_summary},
        )
        assert updated is not None
        if new_status in ("inconsistent", "uncertain", "failed", "pending"):
            _invalidate_downstream(repo, campaign_id, f"qa_{new_status}")
        return updated

    @app.post("/campaigns/{campaign_id}/narrate", dependencies=[Depends(require_auth)], status_code=201)
    def narrate_campaign(campaign_id: str, body: CampaignNarrateRequest) -> dict[str, Any]:
        c = repo.campaigns.get_campaign(campaign_id)
        if not c:
            raise HTTPException(status_code=404, detail="Campaign not found")
        script = (body.script or c.get("narration_script") or c.get("ad_copy") or "").strip()
        if not script:
            raise HTTPException(status_code=400, detail={"code": "SCRIPT_EMPTY", "message": "Narration script is empty. Plan storyboard or enter a script first."})
        lang = c["language"]
        model_id = body.model_id or ("chatterbox-mtl-v3" if lang == "tr" else "kokoro-82m-bf16")
        from studio.audio.service import AudioExecutionService
        svc = AudioExecutionService(repo, scheduler)
        try:
            audio_asset = svc.synthesize_tts(
                text=script,
                model_id=model_id,
                language=lang,
                voice_profile_id=body.voice_profile_id or c.get("voice_profile_id"),
                character_id=c.get("character_id"),
                project_id=c.get("project_id"),
                normalize=True,
            )
        except Exception as exc:
            raise HTTPException(status_code=500, detail={"code": "NARRATION_FAILED", "message": str(exc)}) from exc
        _invalidate_downstream(repo, campaign_id, "narration_updated")
        updated = repo.campaigns.update_campaign(
            campaign_id,
            {
                "narration_script": script,
                "audio_asset_id": audio_asset["id"],
                "current_stage": "narration",
                "status": "planned",
            },
        )
        assert updated is not None
        return updated

    @app.post("/campaigns/{campaign_id}/assemble-video", dependencies=[Depends(require_auth)], status_code=201)
    def assemble_campaign_video(campaign_id: str, body: CampaignAssembleRequest) -> dict[str, Any]:
        c = repo.campaigns.get_campaign(campaign_id)
        if not c:
            raise HTTPException(status_code=404, detail="Campaign not found")
        images = [
            i for i in c["items"]
            if i["kind"] in ("image", "enhanced_image") and i.get("asset_id")
        ]
        if len(images) < c["scene_count"]:
            raise HTTPException(
                status_code=400,
                detail={"code": "SCENES_INCOMPLETE", "message": f"Need {c['scene_count']} generated scenes, found {len(images)}."},
            )
        scenes_payload: list[dict[str, Any]] = []
        subtitles_payload: list[dict[str, Any]] = []
        motions = ("zoom_in", "pan_right", "zoom_out")
        t_cursor = 0.0
        commercial_ok = True
        vo_path: Path | None = None
        vo_duration_s: float = 0.0
        if c.get("audio_asset_id"):
            ar = repo.audio.get_audio_asset(c["audio_asset_id"])
            if ar:
                candidate = safe_resolve(cfg.assets_dir, ar["relative_path"])
                if candidate.exists():
                    vo_path = candidate
                    vo_duration_s = float(ar.get("duration_s") or 0.0)
                    if ar.get("commercial_status") != "allowed":
                        commercial_ok = False
        # Align total video duration & SRT timings to cover full narration without truncation
        num_scenes = len(images)
        eff_scene_dur = body.scene_duration_s
        if vo_duration_s > 0.0 and num_scenes > 0:
            eff_scene_dur = max(body.scene_duration_s, round((vo_duration_s + 0.3) / num_scenes, 2))
        scenes_payload = []
        subtitles_payload = []
        t_cursor = 0.0
        for idx, it in enumerate(sorted(images, key=lambda x: x["scene_index"])):
            a = repo.get_asset(it["asset_id"])
            if not a:
                raise HTTPException(status_code=404, detail=f"Asset {it['asset_id']} missing.")
            img_path = safe_resolve(cfg.assets_dir, a.relative_path)
            if not img_path.exists():
                raise HTTPException(status_code=404, detail=f"Image file missing on disk for {a.id}.")
            if a.commercial_status != CommercialStatus.ALLOWED:
                commercial_ok = False
            scenes_payload.append({
                "image_path": str(img_path),
                "duration_s": eff_scene_dur,
                "motion": motions[idx % len(motions)],
            })
            cap = (c["storyboard"][idx].get("caption") if idx < len(c["storyboard"]) else None) or c["name"]
            subtitles_payload.append({"start_s": round(t_cursor, 2), "end_s": round(t_cursor + eff_scene_dur - 0.1, 2), "text": str(cap)})
            t_cursor += eff_scene_dur
        # Build narration-synced SRT cues so on-screen text matches spoken narration.
        import re as _re
        narration_text = (c.get("narration_script") or "").strip()
        if narration_text and vo_duration_s > 0.0:
            raw_sents = [s.strip() for s in _re.split(r"(?<=[.!?…])\s+", narration_text) if s.strip()]
            if not raw_sents:
                raw_sents = [narration_text]
            total_chars = max(1, sum(len(s) for s in raw_sents))
            subtitles_payload = []
            sc_cur = 0.0
            for si, sent in enumerate(raw_sents):
                share = vo_duration_s * (len(sent) / total_chars)
                end_t = vo_duration_s if si == len(raw_sents) - 1 else min(vo_duration_s, sc_cur + max(0.8, share))
                subtitles_payload.append({"start_s": round(sc_cur, 2), "end_s": round(max(sc_cur + 0.5, end_t - 0.05), 2), "text": sent})
                sc_cur = end_t
        out_dir = cfg.assets_dir / "videos"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_rel = f"videos/campaign_{campaign_id[:8]}_{int(datetime.now(timezone.utc).timestamp())}.mp4"
        out_path = cfg.assets_dir / out_rel
        from studio.video.assembler import assemble_video_project
        t0 = datetime.now(timezone.utc)
        meta = assemble_video_project(
            scenes=scenes_payload,
            out_path=out_path,
            aspect=c["aspect"],
            quality=body.quality,
            voiceover_path=vo_path,
            subtitles=subtitles_payload,
        )
        render_s = (datetime.now(timezone.utc) - t0).total_seconds()
        vp = repo.video.create_project({
            "name": f"{c['name']} Video",
            "project_id": c.get("project_id"),
            "character_id": c.get("character_id"),
            "aspect": c["aspect"],
            "quality": body.quality,
            "scenes": scenes_payload,
            "voiceover_asset_id": c.get("audio_asset_id"),
            "subtitles": subtitles_payload,
            "commercial_allowed": commercial_ok,
        })
        vr = repo.video.record_render({
            "video_project_id": vp["id"],
            "relative_path": out_rel,
            "sha256": meta["sha256"],
            "byte_size": meta["byte_size"],
            "width": meta["width"],
            "height": meta["height"],
            "duration_s": meta["duration_s"],
            "fps": meta["fps"],
            "video_codec": meta["video_codec"],
            "audio_codec": meta.get("audio_codec"),
            "render_s": round(render_s, 3),
            "commercial_allowed": commercial_ok,
        })
        updated = repo.campaigns.update_campaign(
            campaign_id,
            {
                "video_project_id": vp["id"],
                "video_render_id": vr["id"],
                "subtitles": subtitles_payload,
                "current_stage": "approval",
                "status": "awaiting_approval",
            },
        )
        assert updated is not None
        return updated

    @app.post("/campaigns/{campaign_id}/approve", dependencies=[Depends(require_auth)])
    def approve_campaign(campaign_id: str, body: CampaignApproveRequest) -> dict[str, Any]:
        c = repo.campaigns.get_campaign(campaign_id)
        if not c:
            raise HTTPException(status_code=404, detail="Campaign not found")
        items = c["items"]
        images = [i for i in items if i["kind"] in ("image", "enhanced_image") and i["asset_id"]]
        not_passed = [i for i in items if i["kind"] in ("image", "enhanced_image") and i["qa_status"] != "passed"]
        missing: list[str] = []
        if len(images) < c["scene_count"]:
            missing.append(f"images ({len(images)}/{c['scene_count']})")
        for it in images:
            a = repo.get_asset(it["asset_id"])
            if not a or not safe_resolve(cfg.assets_dir, a.relative_path).exists():
                missing.append(f"image file {it['asset_id'][:8]}")
        if not c["audio_asset_id"]:
            missing.append("audio narration")
        else:
            ar = repo.audio.get_audio_asset(c["audio_asset_id"])
            if not ar or not safe_resolve(cfg.assets_dir, ar["relative_path"]).exists():
                missing.append("audio narration file")
        if not c["video_render_id"]:
            missing.append("video render")
        else:
            vr = repo.video.get_render(c["video_render_id"])
            if not vr or not safe_resolve(cfg.assets_dir, vr["relative_path"]).exists():
                missing.append("video render file")
        if body.approved and (missing or not_passed):
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "INCOMPLETE_OR_INCONSISTENT_CAMPAIGN",
                    "message": (
                        f"Cannot approve campaign. Missing: {', '.join(missing) or 'none'}. "
                        f"Items not QA-passed (pending/uncertain/inconsistent/failed): {len(not_passed)}."
                    ),
                },
            )
        state = {
            "approved": body.approved,
            "commercial_export_requested": body.commercial_export,
            "decided_at": datetime.now(timezone.utc).isoformat(),
        }
        updated = repo.campaigns.update_campaign(
            campaign_id,
            {
                "approval_state": state,
                "status": "approved" if body.approved else "rejected",
                "current_stage": "approval",
            },
        )
        assert updated is not None
        return updated

    @app.post("/campaigns/{campaign_id}/run-auto", dependencies=[Depends(require_auth)], status_code=202)
    def run_campaign_auto(campaign_id: str) -> dict[str, Any]:
        """Execute next concrete campaign stage(s) automatically, stopping at human QA/approval checkpoints."""
        import threading

        c = repo.campaigns.get_campaign(campaign_id)
        if not c:
            raise HTTPException(status_code=404, detail="Campaign not found")
        if c.get("cancel_requested"):
            raise HTTPException(status_code=409, detail={"code": "CAMPAIGN_CANCELLED", "message": "Resume campaign before running."})
        with _ACTIVE_CAMPAIGN_LOCK:
            existing = _ACTIVE_CAMPAIGN_THREADS.get(campaign_id)
            if existing is not None and existing.is_alive():
                raise HTTPException(
                    status_code=409,
                    detail={"code": "CAMPAIGN_ALREADY_RUNNING", "message": "A campaign execution is already active."},
                )

        def _worker() -> None:
            try:
                cur = repo.campaigns.get_campaign(campaign_id)
                if not cur or cur.get("cancel_requested"):
                    return
                if not cur["storyboard"]:
                    plan_campaign(campaign_id, CampaignPlanRequest())
                    cur = repo.campaigns.get_campaign(campaign_id)
                if not cur or cur.get("cancel_requested"):
                    return
                imgs = [i for i in cur["items"] if i["kind"] in ("image", "enhanced_image") and i.get("asset_id")]
                if len(imgs) < cur["scene_count"]:
                    generate_campaign_scenes(campaign_id, CampaignGenerateScenesRequest())
                    return
                if any(i["qa_status"] != "passed" for i in imgs):
                    repo.campaigns.update_campaign(campaign_id, {"current_stage": "qa_review", "status": "awaiting_human_review"})
                    return
                if not cur.get("audio_asset_id"):
                    narrate_campaign(campaign_id, CampaignNarrateRequest())
                    cur = repo.campaigns.get_campaign(campaign_id)
                if not cur or cur.get("cancel_requested"):
                    return
                if not cur.get("video_render_id"):
                    assemble_campaign_video(campaign_id, CampaignAssembleRequest())
                    return
                if not cur["approval_state"].get("approved"):
                    repo.campaigns.update_campaign(campaign_id, {"current_stage": "approval", "status": "awaiting_approval"})
            except Exception as exc:
                repo.campaigns.update_campaign(campaign_id, {"status": "failed", "error_message": str(exc)[:400]})
            finally:
                with _ACTIVE_CAMPAIGN_LOCK:
                    _ACTIVE_CAMPAIGN_THREADS.pop(campaign_id, None)

        repo.campaigns.update_campaign(campaign_id, {"status": "running", "error_message": None})
        th = threading.Thread(target=_worker, name=f"campaign-auto-{campaign_id[:8]}", daemon=True)
        with _ACTIVE_CAMPAIGN_LOCK:
            _ACTIVE_CAMPAIGN_THREADS[campaign_id] = th
        th.start()
        return {"campaign_id": campaign_id, "status": "running"}

    @app.get("/campaigns/{campaign_id}/export", dependencies=[Depends(require_auth)])
    def export_campaign_zip(
        campaign_id: str,
        mode: Literal["internal", "commercial"] = Query(default="internal"),
    ) -> FileResponse:
        c = repo.campaigns.get_campaign(campaign_id)
        if not c:
            raise HTTPException(status_code=404, detail="Campaign not found")
        if not c["approval_state"].get("approved"):
            raise HTTPException(
                status_code=400,
                detail={"code": "CAMPAIGN_NOT_APPROVED", "message": "Campaign must be approved before exporting ZIP."},
            )
        images_items = [i for i in c["items"] if i["kind"] in ("image", "enhanced_image") and i.get("asset_id")]
        if len(images_items) < c["scene_count"]:
            raise HTTPException(
                status_code=400,
                detail={"code": "INCOMPLETE_EXPORT", "message": f"Campaign has {len(images_items)}/{c['scene_count']} scene images."},
            )
        not_passed = [i for i in images_items if i["qa_status"] != "passed"]
        if not_passed:
            raise HTTPException(
                status_code=400,
                detail={"code": "QA_NOT_PASSED", "message": f"{len(not_passed)} scene item(s) have not passed QA."},
            )
        if not c.get("audio_asset_id") or not c.get("video_render_id"):
            raise HTTPException(
                status_code=400,
                detail={"code": "INCOMPLETE_EXPORT", "message": "Campaign is missing required narration audio or video render."},
            )
        files_to_zip: list[tuple[str, Path, str, bool]] = []
        blocked: list[str] = []
        for item in images_items:
            aid = item["asset_id"]
            asset = repo.get_asset(aid)
            if not asset:
                raise HTTPException(status_code=404, detail={"code": "ASSET_MISSING", "message": f"Scene asset {aid} missing from database."})
            path = safe_resolve(cfg.assets_dir, asset.relative_path)
            if not path.exists():
                raise HTTPException(status_code=404, detail={"code": "ASSET_FILE_MISSING", "message": f"Scene file missing on disk for {aid}."})
            live_sha = _sha256_file(path)
            if live_sha != asset.sha256:
                raise HTTPException(status_code=409, detail={"code": "INTEGRITY_MISMATCH", "message": f"SHA-256 mismatch for scene asset {aid}."})
            allowed = asset.commercial_status == CommercialStatus.ALLOWED
            if mode == "commercial" and not allowed:
                blocked.append(aid)
            files_to_zip.append((f"images/{asset.id}{path.suffix}", path, live_sha, allowed))
        a_row = repo.audio.get_audio_asset(c["audio_asset_id"])
        if not a_row:
            raise HTTPException(status_code=404, detail={"code": "AUDIO_MISSING", "message": "Narration audio missing from database."})
        ap = safe_resolve(cfg.assets_dir, a_row["relative_path"])
        if not ap.exists():
            raise HTTPException(status_code=404, detail={"code": "AUDIO_FILE_MISSING", "message": "Narration audio file missing on disk."})
        live_a_sha = _sha256_file(ap)
        if a_row.get("sha256") and live_a_sha != a_row["sha256"]:
            raise HTTPException(status_code=409, detail={"code": "INTEGRITY_MISMATCH", "message": "SHA-256 mismatch for narration audio."})
        allowed_a = a_row.get("commercial_status") == "allowed"
        if mode == "commercial" and not allowed_a:
            blocked.append(c["audio_asset_id"])
        files_to_zip.append((f"audio/{ap.name}", ap, live_a_sha, allowed_a))
        v_row = repo.video.get_render(c["video_render_id"])
        if not v_row:
            raise HTTPException(status_code=404, detail={"code": "VIDEO_MISSING", "message": "Video render missing from database."})
        vp = safe_resolve(cfg.assets_dir, v_row["relative_path"])
        if not vp.exists():
            raise HTTPException(status_code=404, detail={"code": "VIDEO_FILE_MISSING", "message": "Video render file missing on disk."})
        live_v_sha = _sha256_file(vp)
        if v_row.get("sha256") and live_v_sha != v_row["sha256"]:
            raise HTTPException(status_code=409, detail={"code": "INTEGRITY_MISMATCH", "message": "SHA-256 mismatch for video render."})
        allowed_v = bool(v_row.get("commercial_allowed"))
        if mode == "commercial" and not allowed_v:
            blocked.append(c["video_render_id"])
        files_to_zip.append((f"video/{vp.name}", vp, live_v_sha, allowed_v))
        if mode == "commercial" and blocked:
            raise HTTPException(
                status_code=403,
                detail={
                    "code": "COMMERCIAL_EXPORT_BLOCKED",
                    "message": f"Commercial export blocked by restricted assets: {', '.join(blocked)}",
                },
            )
        out_dir = cfg.data_dir / "exports"
        out_dir.mkdir(parents=True, exist_ok=True)
        zip_path = out_dir / f"campaign_{campaign_id[:8]}_{mode}.zip"
        manifest = {
            "campaign_id": campaign_id,
            "name": c["name"],
            "mode": mode,
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "files": [
                {"archive_path": ap, "sha256": sha, "commercial_allowed": ok}
                for ap, _, sha, ok in files_to_zip
            ],
        }
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for archive_name, disk_path, _, _ in files_to_zip:
                zf.write(disk_path, arcname=archive_name)
            zf.writestr("manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False))
            if c["ad_copy"]:
                zf.writestr("copy/ad_copy.txt", c["ad_copy"])
            if c["narration_script"]:
                zf.writestr("copy/narration_script.txt", c["narration_script"])
        repo.campaigns.update_campaign(
            campaign_id,
            {"package_path": str(zip_path), "package_sha256": _sha256_file(zip_path)},
        )
        return FileResponse(zip_path, media_type="application/zip", filename=zip_path.name)

    # ---------- P9.3: Missing CRUD, Dependencies & Cleanup ----------
    @app.patch("/assets/{asset_id}", dependencies=[Depends(require_auth)])
    def rename_asset(asset_id: str, body: RenameAssetRequest) -> dict[str, Any]:
        asset = repo.get_asset(asset_id)
        if not asset:
            raise HTTPException(status_code=404, detail="Asset not found")
        with repo._lock, repo.conn:
            if body.prompt is not None:
                repo.conn.execute("UPDATE assets SET prompt=? WHERE id=?", (body.prompt.strip(), asset_id))
            if body.project_id is not None:
                repo.conn.execute("UPDATE assets SET project_id=? WHERE id=?", (body.project_id or None, asset_id))
        updated = repo.get_asset(asset_id)
        assert updated is not None
        return updated.model_dump(mode="json")

    @app.get("/assets/{asset_id}/dependencies", dependencies=[Depends(require_auth)])
    def get_asset_dependencies(asset_id: str) -> dict[str, Any]:
        if not repo.get_asset(asset_id):
            raise HTTPException(status_code=404, detail="Asset not found")
        chars = [c.name for c in repo.list_characters() if asset_id in c.reference_asset_ids]
        prods = [p["name"] for p in repo.products.list_products() if asset_id in p["reference_asset_ids"]]
        camps = [
            c["name"]
            for c in repo.campaigns.list_campaigns()
            if any(i.get("asset_id") == asset_id for i in c["items"])
        ]
        return {"asset_id": asset_id, "characters": chars, "products": prods, "campaigns": camps}

    @app.put("/video/projects/{video_project_id}", dependencies=[Depends(require_auth)])
    def update_video_project(video_project_id: str, body: UpdateVideoProjectRequest) -> dict[str, Any]:
        vp = repo.video.get_project(video_project_id)
        if not vp:
            raise HTTPException(status_code=404, detail="Video project not found")
        merged = dict(vp)
        for k, v in body.model_dump(exclude_none=True).items():
            merged[k] = v
        now = datetime.now(timezone.utc).isoformat()
        with repo._lock, repo.conn:
            repo.conn.execute(
                """
                UPDATE video_projects
                SET name=?, aspect=?, quality=?, fps=?, scenes_json=?,
                    voiceover_asset_id=?, bgm_path=?, subtitles_json=?,
                    version=version+1, updated_at=?
                WHERE id=?
                """,
                (
                    merged["name"],
                    merged["aspect"],
                    merged["quality"],
                    int(merged["fps"]),
                    json.dumps(merged.get("scenes") or []),
                    merged.get("voiceover_asset_id"),
                    merged.get("bgm_path"),
                    json.dumps(merged.get("subtitles") or []),
                    now,
                    video_project_id,
                ),
            )
        updated = repo.video.get_project(video_project_id)
        assert updated is not None
        return updated

    @app.delete("/video/projects/{video_project_id}", dependencies=[Depends(require_auth)])
    def delete_video_project(video_project_id: str) -> dict[str, Any]:
        with repo._lock, repo.conn:
            res = repo.conn.execute("DELETE FROM video_projects WHERE id=?", (video_project_id,))
            if res.rowcount == 0:
                raise HTTPException(status_code=404, detail="Video project not found")
        return {"deleted": True, "id": video_project_id}

    @app.delete("/audio/assets/{audio_id}", dependencies=[Depends(require_auth)])
    def delete_audio_asset(audio_id: str) -> dict[str, Any]:
        with repo._lock, repo.conn:
            res = repo.conn.execute("DELETE FROM audio_assets WHERE id=?", (audio_id,))
            if res.rowcount == 0:
                raise HTTPException(status_code=404, detail="Audio asset not found")
        return {"deleted": True, "id": audio_id}

    @app.delete("/projects/{project_id}/assignments", dependencies=[Depends(require_auth)])
    def remove_project_assignment(project_id: str, body: RemoveAssignmentRequest) -> dict[str, Any]:
        with repo._lock, repo.conn:
            repo.conn.execute(
                "DELETE FROM project_assignments WHERE project_id=? AND kind=? AND target_id=?",
                (project_id, body.kind, body.target_id),
            )
        return repo.projects.list_assignments(project_id)

    @app.delete("/agents/{agent_id}/memory/{memory_id}", dependencies=[Depends(require_auth)])
    def delete_agent_memory(agent_id: str, memory_id: str) -> dict[str, Any]:
        with repo._lock, repo.conn:
            res = repo.conn.execute(
                "DELETE FROM agent_memory WHERE id=? AND agent_id=?",
                (memory_id, agent_id),
            )
            if res.rowcount == 0:
                raise HTTPException(status_code=404, detail="Memory entry not found")
        return {"deleted": True, "id": memory_id}
