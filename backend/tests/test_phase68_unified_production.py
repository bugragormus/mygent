"""Phase 6.8 tests: unified templates, Qwen3 think stripping, combined approval, and safe ZIP packaging."""

from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

import pytest

from studio.production.campaign_packager import (
    PRODUCTION_TEMPLATES,
    CampaignBrief,
    PackagedAsset,
    UnifiedCampaignApproval,
    export_campaign_zip,
    strip_qwen_think,
)


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_five_production_templates_present() -> None:
    expected = {
        "tpl-product-photography-campaign",
        "tpl-character-ugc-campaign",
        "tpl-character-video-campaign",
        "tpl-social-media-content-pack",
        "tpl-unified-media-campaign",
    }
    assert expected.issubset(set(PRODUCTION_TEMPLATES.keys()))


def test_strip_qwen_think_handles_complete_and_truncated_reasoning() -> None:
    assert strip_qwen_think("<think>internal reasoning</think>{\"ok\": true}") == "{\"ok\": true}"
    assert strip_qwen_think("<think>cut off before closing") == ""


def test_unified_campaign_approval_and_commercial_zip_gate(tmp_path: Path) -> None:
    img = tmp_path / "img.png"
    aud = tmp_path / "vo.wav"
    vid = tmp_path / "ad.mp4"
    img.write_bytes(b"PNG")
    aud.write_bytes(b"WAV")
    vid.write_bytes(b"MP4")

    brief = CampaignBrief(campaign_id="c1", name="Test Campaign", brief="Minimal test campaign brief", language="en")
    assets = [
        PackagedAsset(asset_id="i1", kind="image", file_path=str(img), sha256=_sha(img), commercial_allowed=True, approved=True),
        PackagedAsset(asset_id="a1", kind="audio", file_path=str(aud), sha256=_sha(aud), commercial_allowed=True, approved=True),
        PackagedAsset(asset_id="v1", kind="video", file_path=str(vid), sha256=_sha(vid), commercial_allowed=True, approved=True),
    ]

    # Partial approval MUST block packaging!
    partial = UnifiedCampaignApproval(campaign_id="c1", image_approved=True, audio_approved=True, video_approved=False)
    with pytest.raises(PermissionError, match="full approval"):
        export_campaign_zip(brief, {"plan": "ok"}, assets, partial, tmp_path / "out.zip", mode="internal")

    # Full approval -> succeeds and writes valid manifest + files
    full = UnifiedCampaignApproval(campaign_id="c1", image_approved=True, audio_approved=True, video_approved=True)
    res = export_campaign_zip(brief, {"plan": "ok"}, assets, full, tmp_path / "out.zip", mode="commercial")
    assert res["asset_count"] == 3
    with zipfile.ZipFile(tmp_path / "out.zip") as zf:
        names = set(zf.namelist())
        assert "campaign/manifest.json" in names
        assert "campaign/images/img.png" in names
        assert "campaign/audio/vo.wav" in names
        assert "campaign/videos/ad.mp4" in names

    # Restricted asset MUST block commercial export even when fully human-approved!
    assets[1] = assets[1].model_copy(update={"commercial_allowed": False})
    with pytest.raises(PermissionError, match="COMMERCIAL_EXPORT_BLOCKED"):
        export_campaign_zip(brief, {"plan": "ok"}, assets, full, tmp_path / "blocked.zip", mode="commercial")

    # Internal export remains allowed for restricted asset
    internal = export_campaign_zip(brief, {"plan": "ok"}, assets, full, tmp_path / "internal.zip", mode="internal")
    assert internal["asset_count"] == 3

    # Tampered asset fails SHA-256 integrity check!
    img.write_bytes(b"TAMPERED")
    with pytest.raises(ValueError, match="INTEGRITY_MISMATCH"):
        export_campaign_zip(brief, {"plan": "ok"}, assets, full, tmp_path / "tampered.zip", mode="internal")
