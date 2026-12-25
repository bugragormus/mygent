"""Tests for M3.4 Character Engine 2.0: version history, reference attachment, VLM ref forwarding."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from studio.adapters.mock import MockAdapter
from studio.api.app import create_app
from studio.config import Settings
from studio.domain.models import Asset, Review, ReviewVerdict

TOKEN = "char-test-token-123"
HEADERS = {"Authorization": f"Bearer {TOKEN}"}


def _settings(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        cache_dir=tmp_path / "cache",
        session_token=TOKEN,
        worker_mode="mock",
        min_free_disk_gb=0.01,
    )


def test_character_versioning_and_reference_attachment(tmp_path: Path) -> None:
    seen_refs: list[list[Path]] = []

    class _RefCapturingReviewer:
        def evaluate(
            self,
            brief: str,
            shot,
            asset: Asset,
            *,
            character=None,
            reference_image_paths: list[Path] | None = None,
        ) -> Review:
            seen_refs.append(reference_image_paths or [])
            return Review(
                asset_id=asset.id,
                verdict=ReviewVerdict.PASS,
                issues=[],
                evidence=["ref comparison checked"],
                suggested_changes=[],
                scores=None,
                reviewer_model="ref-stub",
            )

    app = create_app(
        _settings(tmp_path),
        adapter=MockAdapter(delay_s=0.01),
        reviewer=_RefCapturingReviewer(),
    )
    with TestClient(app) as client:
        # Generate a fictional reference asset.
        gen = client.post(
            "/jobs/generate",
            headers=HEADERS,
            json={"model_id": "z-image-turbo-q4", "prompt": "fictional ceramic mug ref"},
        )
        jid = gen.json()["job"]["id"]
        ref_id = None
        for _ in range(100):
            j = client.get(f"/jobs/{jid}", headers=HEADERS).json()
            if j["status"] == "succeeded":
                ref_id = j["asset_id"]
                break
            time.sleep(0.05)
        assert ref_id is not None

        char = client.post(
            "/characters",
            headers=HEADERS,
            json={"name": "Mira", "appearance": "short dark hair", "style": "editorial"},
        ).json()
        cid = char["id"]
        assert char["is_synthetic"] is True

        # Update creates v1 history snapshot.
        upd = client.put(
            f"/characters/{cid}",
            headers=HEADERS,
            json={"style": "warm golden daylight", "change_note": "refine lighting"},
        )
        assert upd.status_code == 200
        assert upd.json()["style"] == "warm golden daylight"

        # Attach reference PNG creates v2 history snapshot.
        attached = client.post(
            f"/characters/{cid}/references",
            headers=HEADERS,
            json={"asset_id": ref_id},
        )
        assert attached.status_code == 200
        assert ref_id in attached.json()["reference_asset_ids"]

        versions = client.get(f"/characters/{cid}/versions", headers=HEADERS).json()
        assert len(versions) == 2

        # Run workflow with this character -> reviewer MUST receive the actual reference PNG path!
        wf = client.post(
            "/workflows/run",
            headers=HEADERS,
            json={"brief": "Kitchen scene", "shot_count": 1, "character_id": cid},
        )
        assert wf.status_code == 202
        rid = wf.json()["workflow_run"]["id"]
        for _ in range(100):
            if client.get(f"/workflows/{rid}", headers=HEADERS).json()["status"] == "awaiting_human_review":
                break
            time.sleep(0.05)
        assert len(seen_refs) == 1
        assert len(seen_refs[0]) == 1
        assert seen_refs[0][0].exists()
