"""Phase 6.7E tests: Reference-first modes, prompt composer, combined media approval, and rights closure."""

from __future__ import annotations

import pytest

from studio.domain.character_production import (
    CharacterGenerationMode,
    CharacterProductionProfile,
    CombinedMediaApprovalState,
    SceneInstructions,
    compose_character_prompt,
    resolve_generation_kwargs,
)


def test_reference_mode_requires_no_lora_or_training() -> None:
    profile = CharacterProductionProfile(
        character_id="mila",
        character_version=1,
        default_mode=CharacterGenerationMode.REFERENCE,
        stable_identity="young adult woman with auburn bob hair, green eyes",
        ordered_reference_ids=["ref_01", "ref_02"],
        trigger_token="mygent_mila",
    )
    kw = resolve_generation_kwargs(profile)
    assert kw["mode"] == "reference"
    assert kw["lora_id"] is None
    assert kw["reference_asset_ids"] == ["ref_01", "ref_02"]

    prompt = compose_character_prompt(
        profile,
        SceneInstructions(scene="sunlit kitchen", clothing="cream cardigan", product_interaction="holding ceramic mug"),
    )
    # Reference mode does not inject LoRA trigger token unnecessarily
    assert "mygent_mila" not in prompt
    assert "wearing cream cardigan" in prompt
    assert "holding ceramic mug" in prompt
    assert "navy sweater" not in prompt


def test_lora_and_hybrid_modes_route_correctly_and_validate_adapter() -> None:
    base = CharacterProductionProfile(
        character_id="mila",
        default_mode=CharacterGenerationMode.LORA,
        ordered_reference_ids=["ref_01"],
        trigger_token="mygent_mila",
        stable_identity="auburn bob",
    )
    with pytest.raises(ValueError, match="lora_id"):
        resolve_generation_kwargs(base)

    lora_p = base.model_copy(update={"lora_id": "lora-16", "lora_strength": 0.75})
    kw_l = resolve_generation_kwargs(lora_p)
    assert kw_l["reference_asset_ids"] == []
    assert kw_l["lora_id"] == "lora-16"
    assert kw_l["lora_scale"] == 0.75
    assert "mygent_mila" in compose_character_prompt(lora_p, SceneInstructions(scene="studio"))

    hyb_p = lora_p.model_copy(update={"default_mode": CharacterGenerationMode.HYBRID})
    kw_h = resolve_generation_kwargs(hyb_p)
    assert kw_h["reference_asset_ids"] == ["ref_01"]
    assert kw_h["lora_id"] == "lora-16"
    assert kw_h["lora_scale"] == 0.75


def test_combined_media_approval_partial_invalidation_and_license_gate() -> None:
    state = CombinedMediaApprovalState(
        campaign_run_id="run-1",
        image_asset_hashes={"img-1": "aaa"},
        audio_asset_hashes={"aud-1": "bbb"},
        image_approved=True,
        audio_approved=False,
        image_commercial_allowed=True,
        audio_commercial_allowed=True,
    )
    # Image-only approval MUST NOT approve combined campaign!
    assert state.is_fully_approved() is False
    assert state.is_commercial_export_allowed() is False

    # Audio-only approval also insufficient
    state.image_approved = False
    state.audio_approved = True
    assert state.is_fully_approved() is False

    # Both approved -> allowed
    state.image_approved = True
    assert state.is_fully_approved() is True
    assert state.is_commercial_export_allowed() is True

    # Human approval NEVER overrides restricted audio or image license!
    state.audio_commercial_allowed = False
    assert state.is_fully_approved() is True
    assert state.is_commercial_export_allowed() is False
    state.audio_commercial_allowed = True

    # Regeneration invalidates ONLY the regenerated media approval
    state.invalidate_on_regeneration(new_image_hashes={"img-1": "ccc"})
    assert state.image_approved is False
    assert state.audio_approved is True
    assert state.is_fully_approved() is False

    # Rejection blocks export even if both flags true
    state.image_approved = True
    state.rejected = True
    assert state.is_fully_approved() is False
    assert state.is_commercial_export_allowed() is False
