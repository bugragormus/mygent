"""Phase 6.7E: Reference-first character production modes, prompt composer, and combined media approval.

Training is NEVER required for character creation or production.
- Reference Mode (default): FLUX.2 Klein 4B + ordered reference asset IDs (no LoRA needed).
- LoRA Mode (advanced): compatible validated LoRA adapter + strength + trigger token.
- Hybrid Mode (advanced): ordered reference asset IDs + compatible validated LoRA adapter.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class CharacterGenerationMode(str, Enum):
    REFERENCE = "reference"
    LORA = "lora"
    HYBRID = "hybrid"


class CharacterProductionProfile(BaseModel):
    character_id: str
    character_version: int = Field(default=1, ge=1)
    default_mode: CharacterGenerationMode = CharacterGenerationMode.REFERENCE
    model_id: str = "flux2-klein-4b-q4"
    ordered_reference_ids: list[str] = Field(default_factory=list, max_length=4)
    lora_id: str | None = None
    lora_strength: float = Field(default=0.6, ge=0.0, le=2.0)
    trigger_token: str = ""
    stable_identity: str = ""
    default_voice_profile_id: str | None = None
    default_voice_profile_version: int | None = None
    commercial_allowed: bool = True


class SceneInstructions(BaseModel):
    scene: str = Field(min_length=1, max_length=600)
    clothing: str = ""
    accessories: str = ""
    hairstyle: str = ""
    expression: str = ""
    pose: str = ""
    camera_angle: str = ""
    camera_framing: str = ""
    lighting: str = ""
    product_interaction: str = ""


def compose_character_prompt(profile: CharacterProductionProfile, scene: SceneInstructions) -> str:
    """Compose a production prompt separating stable identity from variable scene/clothing.

    Never copies reference clothing/background/pose automatically.
    Includes trigger token only when a LoRA or Hybrid mode is selected.
    """
    parts: list[str] = []
    if profile.default_mode in (CharacterGenerationMode.LORA, CharacterGenerationMode.HYBRID) and profile.trigger_token.strip():
        parts.append(profile.trigger_token.strip())
    if profile.stable_identity.strip():
        parts.append(profile.stable_identity.strip())
    if scene.clothing.strip():
        parts.append(f"wearing {scene.clothing.strip()}")
    if scene.accessories.strip():
        parts.append(scene.accessories.strip())
    if scene.hairstyle.strip():
        parts.append(scene.hairstyle.strip())
    if scene.pose.strip():
        parts.append(scene.pose.strip())
    if scene.expression.strip():
        parts.append(scene.expression.strip())
    if scene.product_interaction.strip():
        parts.append(scene.product_interaction.strip())
    parts.append(scene.scene.strip())
    if scene.camera_angle.strip():
        parts.append(scene.camera_angle.strip())
    if scene.camera_framing.strip():
        parts.append(scene.camera_framing.strip())
    if scene.lighting.strip():
        parts.append(scene.lighting.strip())
    return ", ".join(p for p in parts if p)


def resolve_generation_kwargs(profile: CharacterProductionProfile) -> dict[str, Any]:
    """Translate a CharacterProductionProfile into explicit runtime GenerationRequest kwargs.

    Reference Mode requires ZERO LoRA/training. LoRA/Hybrid Modes validate adapter presence.
    """
    mode = profile.default_mode
    if mode == CharacterGenerationMode.REFERENCE:
        return {
            "model_id": profile.model_id,
            "reference_asset_ids": list(profile.ordered_reference_ids),
            "lora_id": None,
            "lora_scale": 0.0,
            "mode": mode.value,
        }
    if mode == CharacterGenerationMode.LORA:
        if not profile.lora_id:
            raise ValueError("LoRA mode requires a valid lora_id.")
        return {
            "model_id": profile.model_id,
            "reference_asset_ids": [],
            "lora_id": profile.lora_id,
            "lora_scale": float(profile.lora_strength),
            "mode": mode.value,
        }
    # HYBRID
    if not profile.lora_id:
        raise ValueError("Hybrid mode requires a valid lora_id.")
    return {
        "model_id": profile.model_id,
        "reference_asset_ids": list(profile.ordered_reference_ids),
        "lora_id": profile.lora_id,
        "lora_scale": float(profile.lora_strength),
        "mode": mode.value,
    }


class CombinedMediaApprovalState(BaseModel):
    campaign_run_id: str
    image_asset_hashes: dict[str, str] = Field(default_factory=dict)  # asset_id -> sha256
    audio_asset_hashes: dict[str, str] = Field(default_factory=dict)  # asset_id -> sha256
    image_approved: bool = False
    audio_approved: bool = False
    image_commercial_allowed: bool = True
    audio_commercial_allowed: bool = True
    rejected: bool = False
    note: str = ""

    def is_fully_approved(self) -> bool:
        if self.rejected:
            return False
        has_img = bool(self.image_asset_hashes)
        has_aud = bool(self.audio_asset_hashes)
        img_ok = (not has_img) or self.image_approved
        aud_ok = (not has_aud) or self.audio_approved
        return (has_img or has_aud) and img_ok and aud_ok

    def is_commercial_export_allowed(self) -> bool:
        """Human approval can NEVER override commercial license restrictions."""
        return (
            self.is_fully_approved()
            and self.image_commercial_allowed
            and self.audio_commercial_allowed
        )

    def invalidate_on_regeneration(self, *, new_image_hashes: dict[str, str] | None = None, new_audio_hashes: dict[str, str] | None = None) -> None:
        if new_image_hashes is not None and new_image_hashes != self.image_asset_hashes:
            self.image_asset_hashes = dict(new_image_hashes)
            self.image_approved = False
        if new_audio_hashes is not None and new_audio_hashes != self.audio_asset_hashes:
            self.audio_asset_hashes = dict(new_audio_hashes)
            self.audio_approved = False
