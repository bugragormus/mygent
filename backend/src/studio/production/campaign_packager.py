"""Phase 6.8: Unified autonomous media production schemas, templates, approval & safe ZIP packager.

Reuses existing asset provenance, restrictive commercial rights defaults, and path-safe writes.
Human approval NEVER overrides commercial license restrictions.
Commercial eligibility is re-evaluated at export time across every included asset.
"""

from __future__ import annotations

import hashlib
import json
import re
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

PRODUCTION_TEMPLATES: dict[str, dict[str, Any]] = {
    "tpl-product-photography-campaign": {
        "id": "tpl-product-photography-campaign",
        "name": "Product Photography Campaign",
        "character_optional": True,
        "requires_video": False,
        "requires_audio": False,
        "stages": ["brief", "creative_plan", "image_generation", "quality_review", "enhancement", "approval", "export"],
    },
    "tpl-character-ugc-campaign": {
        "id": "tpl-character-ugc-campaign",
        "name": "Character UGC Campaign",
        "character_optional": False,
        "requires_video": False,
        "requires_audio": True,
        "stages": ["brief", "character_resolution", "scene_plan", "reference_generation", "identity_review", "enhancement", "script", "voice_synthesis", "approval", "export"],
    },
    "tpl-character-video-campaign": {
        "id": "tpl-character-video-campaign",
        "name": "Character Video Campaign",
        "character_optional": False,
        "requires_video": True,
        "requires_audio": True,
        "stages": ["brief", "character_resolution", "storyboard", "scene_generation", "identity_review", "script", "voice_synthesis", "video_assembly", "subtitles", "combined_approval", "export"],
    },
    "tpl-social-media-content-pack": {
        "id": "tpl-social-media-content-pack",
        "name": "Social Media Content Pack",
        "character_optional": True,
        "requires_video": False,
        "requires_audio": False,
        "stages": ["brief", "campaign_plan", "image_generation", "social_copy", "platform_formatting", "approval", "export"],
    },
    "tpl-unified-media-campaign": {
        "id": "tpl-unified-media-campaign",
        "name": "Unified Media Campaign",
        "character_optional": True,
        "requires_video": True,
        "requires_audio": True,
        "stages": ["brief", "creative_director", "image_character_production", "quality_review", "enhancement", "script_copy", "voice_synthesis", "video_assembly", "subtitles", "combined_approval", "export"],
    },
}


class CampaignBrief(BaseModel):
    campaign_id: str = Field(min_length=1, max_length=64)
    project_id: str = "default"
    template_id: str = "tpl-unified-media-campaign"
    name: str = Field(min_length=1, max_length=120)
    brief: str = Field(min_length=5, max_length=2000)
    product_description: str = ""
    brand_name: str = ""
    language: str = Field(default="en", pattern="^(tr|en)$")
    character_id: str | None = None
    voice_profile_id: str | None = None
    aspect: str = Field(default="9:16", pattern="^(9:16|1:1|16:9)$")
    scene_count: int = Field(default=3, ge=1, le=8)
    retry_limit: int = Field(default=1, ge=0, le=3)


class PackagedAsset(BaseModel):
    asset_id: str
    kind: str  # image | audio | video | subtitle | script | social_copy
    file_path: str
    sha256: str
    commercial_allowed: bool = False
    model_id: str = ""
    model_revision: str = ""
    approved: bool = False


class UnifiedCampaignApproval(BaseModel):
    campaign_id: str
    image_approved: bool = False
    audio_approved: bool = False
    video_approved: bool = False
    rejected: bool = False
    note: str = ""

    def check_package_approved(self, assets: list[PackagedAsset]) -> bool:
        if self.rejected or not assets:
            return False
        has_img = any(a.kind == "image" for a in assets)
        has_aud = any(a.kind == "audio" for a in assets)
        has_vid = any(a.kind == "video" for a in assets)
        if has_img and not self.image_approved:
            return False
        if has_aud and not self.audio_approved:
            return False
        if has_vid and not self.video_approved:
            return False
        return True


def _safe_filename(name: str) -> str:
    base = Path(name).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    if not cleaned or cleaned.startswith("."):
        raise ValueError(f"Unsafe filename rejected: {name!r}")
    return cleaned


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(blk)
    return h.hexdigest()


def strip_qwen_think(text: str) -> str:
    """Remove Qwen3 <think>...</think> reasoning preamble safely before JSON parsing."""
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    if "<think>" in cleaned:
        # Truncated thinking block with no closing tag: reject as incomplete reasoning!
        return ""
    return cleaned


def export_campaign_zip(
    brief: CampaignBrief,
    plan: dict[str, Any],
    assets: list[PackagedAsset],
    approval: UnifiedCampaignApproval,
    out_zip: Path,
    *,
    mode: str = "internal",
) -> dict[str, Any]:
    """Package campaign deliverables into a safe ZIP archive.

    Re-checks commercial eligibility & integrity at export time.
    Human approval NEVER overrides restricted source asset licenses.
    """
    if mode not in ("internal", "commercial"):
        raise ValueError(f"Invalid export mode: {mode}")
    if not approval.check_package_approved(assets):
        raise PermissionError("Campaign package requires full approval for all included media types.")
    if mode == "commercial":
        blocked = [a.asset_id for a in assets if not a.commercial_allowed]
        if blocked:
            raise PermissionError(
                f"COMMERCIAL_EXPORT_BLOCKED: restricted or unknown-rights assets in package: {blocked}"
            )

    kind_dirs = {
        "image": "images",
        "audio": "audio",
        "video": "videos",
        "subtitle": "subtitles",
        "script": "scripts",
        "social_copy": "social-copy",
    }
    manifest_assets: list[dict[str, Any]] = []
    out_zip.parent.mkdir(parents=True, exist_ok=True)
    tmp_zip = out_zip.with_suffix(".tmp.zip")
    try:
        with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(
                "campaign/campaign-plan.json",
                json.dumps(plan, indent=2, ensure_ascii=False),
            )
            for a in assets:
                fp = Path(a.file_path)
                if not fp.exists() or fp.is_symlink():
                    raise FileNotFoundError(f"Asset missing or symlinked: {a.asset_id}")
                actual_sha = _sha256_file(fp)
                if actual_sha != a.sha256:
                    raise ValueError(f"INTEGRITY_MISMATCH for asset {a.asset_id}")
                folder = kind_dirs.get(a.kind, "other")
                arcname = f"campaign/{folder}/{_safe_filename(fp.name)}"
                zf.write(fp, arcname=arcname)
                manifest_assets.append({
                    "asset_id": a.asset_id,
                    "kind": a.kind,
                    "archive_path": arcname,
                    "sha256": actual_sha,
                    "byte_size": fp.stat().st_size,
                    "commercial_allowed": a.commercial_allowed,
                    "model_id": a.model_id,
                    "model_revision": a.model_revision,
                })
            manifest = {
                "campaign_id": brief.campaign_id,
                "template_id": brief.template_id,
                "name": brief.name,
                "language": brief.language,
                "export_mode": mode,
                "exported_at": datetime.now(timezone.utc).isoformat(),
                "approved": True,
                "commercial_eligible": all(a.commercial_allowed for a in assets),
                "assets": manifest_assets,
            }
            zf.writestr("campaign/manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False))
            zf.writestr(
                "campaign/licenses/RIGHTS_SUMMARY.txt",
                f"Campaign: {brief.name}\nMode: {mode}\n"
                + "\n".join(
                    f"- {m['asset_id']} ({m['kind']}): commercial_allowed={m['commercial_allowed']} model={m['model_id']}"
                    for m in manifest_assets
                )
                + "\n",
            )
        tmp_zip.rename(out_zip)
    finally:
        tmp_zip.unlink(missing_ok=True)
    return {
        "zip_path": str(out_zip),
        "byte_size": out_zip.stat().st_size,
        "sha256": _sha256_file(out_zip),
        "asset_count": len(manifest_assets),
        "export_mode": mode,
    }
