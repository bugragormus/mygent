"""Unit tests for M2 PhotoAgent strict parser & M3 SeedVR2 safe resolution admission."""

from __future__ import annotations

import pytest
from pathlib import Path

from studio.adapters.photoagent import parse_photoagent_rating, PhotoAgentAdapter
from studio.adapters.seedvr2 import SeedVR2Adapter, MAX_SAFE_RESOLUTION, MIN_SAFE_RESOLUTION


@pytest.mark.parametrize(
    "raw,expected_rating,expected_norm,expected_status",
    [
        ("<answer>5</answer>", 5, 1.0, "ok_answer_tag"),
        ("<answer>4</answer>", 4, 0.75, "ok_answer_tag"),
        ("Thinking...\n<answer> 3 </answer>\n", 3, 0.5, "ok_answer_tag"),
        ("<answer>1</answer>", 1, 0.0, "ok_answer_tag"),
        ("2", 2, 0.25, "ok_bare_digit"),
        ("", None, None, "empty_response"),
        ("<answer>6</answer>", None, None, "invalid_answer_tag"),
        ("<answer>0</answer>", None, None, "invalid_answer_tag"),
        ("Great photo! I give it a 4 out of 5.", None, None, "malformed_response"),
    ],
)
def test_parse_photoagent_rating_strict(raw, expected_rating, expected_norm, expected_status) -> None:
    rating, norm, status = parse_photoagent_rating(raw)
    assert rating == expected_rating
    assert norm == expected_norm
    assert status == expected_status


def test_photoagent_unavailable_when_missing_snapshot(tmp_path: Path) -> None:
    adapter = PhotoAgentAdapter(snapshot_dir=tmp_path / "missing")
    ok, reason = adapter.is_available()
    assert ok is False
    assert reason is not None


def test_seedvr2_resolution_and_softness_bounds(tmp_path: Path) -> None:
    snap = tmp_path / "snap"
    snap.mkdir()
    (snap / "seedvr2_ema_3b_fp16.safetensors").write_bytes(b"fake")
    (snap / "ema_vae_fp16.safetensors").write_bytes(b"fake")
    img = tmp_path / "in.png"
    img.write_bytes(b"fake")

    adapter = SeedVR2Adapter(snapshot_dir=snap)
    with pytest.raises(ValueError, match="outside safe bounds"):
        adapter.upscale_image(img, tmp_path / "out.png", resolution=MAX_SAFE_RESOLUTION + 64)
    with pytest.raises(ValueError, match="outside safe bounds"):
        adapter.upscale_image(img, tmp_path / "out.png", resolution=MIN_SAFE_RESOLUTION - 64)
    with pytest.raises(ValueError, match="Softness"):
        adapter.upscale_image(img, tmp_path / "out.png", resolution=1024, softness=1.5)
