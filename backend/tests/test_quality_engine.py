"""Tests for M3.3 Intelligent Quality & Revision Engine."""

from __future__ import annotations

import pytest

from studio.agents.quality import build_detailed_report
from studio.agents.roles import ShotSpec
from studio.domain.models import Asset, Review, ReviewVerdict


def test_detailed_report_separates_measured_and_subjective() -> None:
    asset = Asset(
        id="asset-1",
        relative_path="as/asset-1.png",
        sha256="a" * 64,
        byte_size=4096,
        width=512,
        height=512,
        prompt="ceramic mug",
        seed=42,
        model_id="z-image-turbo-q4",
        model_revision="f427e257",
        params={"peak_mlx_memory_mb": 4311.0},
    )
    review = Review(
        asset_id=asset.id,
        verdict=ReviewVerdict.RETRY,
        issues=["Slightly dark shadows"],
        evidence=["Mug visible on oak table"],
        suggested_changes=["Brighten window light"],
        scores=None,
        reviewer_model="mlx-community/Qwen2.5-VL-7B-Instruct-4bit",
    )
    report = build_detailed_report(asset, review)
    assert report.measured_metrics.width == 512
    assert report.measured_metrics.peak_mlx_memory_mb == 4311.0
    assert report.subjective_assessment.prompt_adherence == "not_evaluated"
    assert review.scores is None  # No fabricated numeric quality scores.


def test_revise_prompt_uses_llm_not_rule_based_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    from studio.adapters import mlx_agents

    captured: dict = {}

    def fake_cli(cmd, *, timeout_s, cancel_event=None):
        captured["cmd"] = cmd
        return (
            "==========\nMinimalist cream ceramic mug on sunlit oak table, soft morning window light\n==========\n",
            "",
        )

    monkeypatch.setattr(mlx_agents, "run_cancellable_cli", fake_cli)
    planner = mlx_agents.MlxLmPlanner(executable="/bin/echo")
    shot = ShotSpec(
        index=1,
        title="Hero",
        composition="eye-level",
        lighting="window",
        prompt="ceramic mug",
    )
    review = Review(
        asset_id="a1",
        verdict=ReviewVerdict.RETRY,
        issues=["Too dark"],
        evidence=[],
        suggested_changes=["Add soft morning window light"],
        scores=None,
        reviewer_model="test-vlm",
    )
    revised = planner.revise_prompt(shot, review, 1)
    assert revised == "Minimalist cream ceramic mug on sunlit oak table, soft morning window light"
    assert "Too dark" in " ".join(captured["cmd"])
    assert "Add soft morning window light" in " ".join(captured["cmd"])
