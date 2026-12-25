"""Tests for M3 deterministic multi-agent workflow orchestration."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from studio.adapters.mock import MockAdapter
from studio.agents.roles import RuleBasedPlanner, ShotSpec
from studio.api.app import create_app
from studio.config import Settings
from studio.domain.models import Asset, Character, Review, ReviewVerdict

TOKEN = "test-token-not-secret-123"
HEADERS = {"Authorization": f"Bearer {TOKEN}"}


def _settings(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        cache_dir=tmp_path / "cache",
        session_token=TOKEN,
        worker_mode="mock",
        min_free_disk_gb=0.01,
    )


class _AlwaysRetryReviewer:
    def evaluate(self, brief: str, shot: ShotSpec, asset: Asset, *, character: Character | None = None) -> Review:
        return Review(
            asset_id=asset.id,
            verdict=ReviewVerdict.RETRY,
            issues=["Lighting slightly flat"],
            evidence=["Test deterministic retry"],
            suggested_changes=["Increase contrast and window shadow depth"],
            scores=None,
            reviewer_model="stub-retry",
        )


class _CrashingReviewer:
    def evaluate(self, brief: str, shot: ShotSpec, asset: Asset, *, character: Character | None = None) -> Review:
        raise RuntimeError("VLM process crashed")


def test_planner_injects_character_and_mitigates_smartphone_trap() -> None:
    char = Character(
        name="Mira",
        appearance="short dark hair, denim apron",
        style="warm editorial film grain",
    )
    plan = RuleBasedPlanner().plan(
        "Ceramic mug on oak table, smartphone photo",
        shot_count=3,
        character=char,
    )
    assert len(plan.shots) == 3
    prompts = [s.prompt for s in plan.shots]
    assert len(set(prompts)) == 3
    for p in prompts:
        assert "smartphone photo" not in p
        assert "short dark hair, denim apron" in p
        assert "fictional synthetic character" in p


def test_workflow_three_shots_manual_fallback(tmp_path: Path) -> None:
    app = create_app(_settings(tmp_path), adapter=MockAdapter(delay_s=0.02))
    with TestClient(app) as client:
        char = client.post(
            "/characters",
            headers=HEADERS,
            json={"name": "Deniz", "appearance": "linen shirt", "style": "minimalist daylight"},
        ).json()

        resp = client.post(
            "/workflows/run",
            headers=HEADERS,
            json={
                "brief": "Minimalist artisan coffee campaign",
                "shot_count": 3,
                "max_retries": 2,
                "character_id": char["id"],
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["workflow_run"]["status"] == "awaiting_human_review"
        assert data["workflow_run"]["retry_count"] == 0
        assert len(data["shots"]) == 3

        for shot in data["shots"]:
            assert shot["asset_id"] is not None
            assert shot["verdict"] == "manual"
            reviews = client.get(f"/assets/{shot['asset_id']}/reviews", headers=HEADERS).json()
            assert len(reviews) == 1
            assert reviews[0]["scores"] is None  # no fabricated scores

        listed = client.get("/workflows", headers=HEADERS).json()
        assert len(listed) == 1


def test_workflow_retry_cap_is_bounded_to_two(tmp_path: Path) -> None:
    app = create_app(
        _settings(tmp_path),
        adapter=MockAdapter(delay_s=0.01),
        reviewer=_AlwaysRetryReviewer(),
    )
    with TestClient(app) as client:
        resp = client.post(
            "/workflows/run",
            headers=HEADERS,
            json={"brief": "Studio ceramic bowl", "shot_count": 1, "max_retries": 2},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["workflow_run"]["retry_count"] == 2
        assert len(data["shots"][0]["attempts"]) == 3  # initial + 2 retries
        assert data["workflow_run"]["status"] == "awaiting_human_review"


def test_workflow_reviewer_error_never_auto_approves(tmp_path: Path) -> None:
    app = create_app(
        _settings(tmp_path),
        adapter=MockAdapter(delay_s=0.01),
        reviewer=_CrashingReviewer(),
    )
    with TestClient(app) as client:
        resp = client.post(
            "/workflows/run",
            headers=HEADERS,
            json={"brief": "Morning tea scene", "shot_count": 1, "max_retries": 2},
        )
        assert resp.status_code == 200
        shot = resp.json()["shots"][0]
        assert shot["verdict"] == "manual"
        reviews = client.get(f"/assets/{shot['asset_id']}/reviews", headers=HEADERS).json()
        assert reviews[0]["reviewer_model"] == "error-fallback"
        asset = client.get(f"/assets/{shot['asset_id']}", headers=HEADERS).json()
        assert asset["approved"] is False
