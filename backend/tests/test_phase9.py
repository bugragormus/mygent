"""Phase 9 integration tests exercising the ACTUAL public execution path (no direct DB injection of outputs)."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from studio.adapters.mlx_agents import MlxLmPlanner
from studio.adapters.mock import MockAdapter
from studio.api.app import create_app
from studio.config import Settings

REPO_ROOT = Path(__file__).resolve().parents[2]
TOKEN = "phase9-test-token-123456"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


def _client(tmp_path: Path) -> TestClient:
    cfg = Settings(
        data_dir=tmp_path / "data",
        cache_dir=tmp_path / "cache",
        session_token=TOKEN,
        worker_mode="mock",
    )
    return TestClient(create_app(cfg, adapter=MockAdapter()))


def test_mlx_lm_planner_public_interface() -> None:
    planner = MlxLmPlanner(model="mlx-community/Qwen3-4B-4bit", revision="abc123")
    assert hasattr(planner, "generate_text")
    assert planner.model == "mlx-community/Qwen3-4B-4bit"
    assert planner.revision == "abc123"


def test_phase9_product_character_ref_propagation_and_dependencies(tmp_path: Path) -> None:
    client = _client(tmp_path)
    proj = client.post("/projects", json={"name": "Lamp Co"}, headers=AUTH).json()

    img = REPO_ROOT / "outputs/phase68/campaign_b_en_product/product_1.png"
    imp = client.post("/assets/import", json={"file_path": str(img), "project_id": proj["id"]}, headers=AUTH)
    assert imp.status_code == 201, imp.text
    lamp_asset_id = imp.json()["asset"]["id"]

    prod = client.post(
        "/products",
        json={"name": "Minimalist Lamp", "project_id": proj["id"], "category": "Lighting"},
        headers=AUTH,
    ).json()
    p_ref = client.post(f"/products/{prod['id']}/references", json={"asset_id": lamp_asset_id}, headers=AUTH).json()
    assert lamp_asset_id in p_ref["reference_asset_ids"]
    assert p_ref["commercial_status"] == "restricted"

    dup = client.post(f"/products/{prod['id']}/duplicate", headers=AUTH).json()
    assert dup["id"] != prod["id"]

    locked = client.put(f"/products/{prod['id']}/lock", json={"locked": True}, headers=AUTH).json()
    assert locked["is_locked"] is True
    assert lamp_asset_id in locked["locked_reference_ids"]

    char = client.post(
        "/characters",
        json={"name": "Selin", "appearance": "short dark hair", "style": "editorial"},
        headers=AUTH,
    ).json()
    ref2 = REPO_ROOT / "outputs/phase67b/refs/ref_01.png"
    a2 = client.post(
        "/assets/import",
        json={"file_path": str(ref2), "character_id": char["id"], "attach_as_reference": True},
        headers=AUTH,
    ).json()["asset"]["id"]
    approved_char = client.post(
        f"/characters/{char['id']}/approve-identity",
        json={"asset_id": a2},
        headers=AUTH,
    ).json()
    assert approved_char["primary_reference_id"] == a2

    # Reference propagation rejects T2I-only model explicitly
    bad_gen = client.post(
        "/jobs/generate",
        json={"model_id": "z-image-turbo-q4", "prompt": "lamp on desk", "product_id": prod["id"]},
        headers=AUTH,
    )
    assert bad_gen.status_code == 400
    assert bad_gen.json()["detail"]["code"] == "REFERENCE_MODEL_REQUIRED"

    # Reference propagation succeeds on FLUX.2 Klein 4B with BOTH product + character refs
    ok_gen = client.post(
        "/jobs/generate",
        json={
            "model_id": "flux2-klein-4b-q4",
            "prompt": "Selin holding minimalist lamp",
            "product_id": prod["id"],
            "character_id": char["id"],
        },
        headers=AUTH,
    )
    assert ok_gen.status_code == 202, ok_gen.text
    job_refs = ok_gen.json()["job"]["request"]["reference_asset_ids"]
    assert lamp_asset_id in job_refs
    assert a2 in job_refs

    deps = client.get(f"/assets/{lamp_asset_id}/dependencies", headers=AUTH).json()
    assert "Minimalist Lamp" in deps["products"]

    removed = client.delete(f"/characters/{char['id']}/references/{a2}", headers=AUTH).json()
    assert a2 not in removed["reference_asset_ids"]

    renamed = client.patch(f"/assets/{lamp_asset_id}", json={"prompt": "Hero Lamp Photo"}, headers=AUTH).json()
    assert renamed["prompt"] == "Hero Lamp Photo"


def test_phase9_public_campaign_execution_snapshot_and_strict_gates(tmp_path: Path) -> None:
    with _client(tmp_path) as client:

        # Import lamp reference and lock it on Product
        img = REPO_ROOT / "outputs/phase68/campaign_b_en_product/product_1.png"
        imp_id = client.post("/assets/import", json={"file_path": str(img)}, headers=AUTH).json()["asset"]["id"]
        prod = client.post("/products", json={"name": "Desk Lamp"}, headers=AUTH).json()
        client.post(f"/products/{prod['id']}/references", json={"asset_id": imp_id}, headers=AUTH)
        client.put(f"/products/{prod['id']}/lock", json={"locked": True}, headers=AUTH)

        camp = client.post(
            "/campaigns",
            json={
                "name": "Lamp Campaign",
                "brief": "Minimalist desk lamp launch",
                "language": "tr",
                "scene_count": 1,
                "product_id": prod["id"],
            },
            headers=AUTH,
        ).json()
        assert camp["reference_snapshot"]["product"]["references"][0]["asset_id"] == imp_id

        # Removing live product reference MUST NOT alter the immutable campaign snapshot
        client.delete(f"/products/{prod['id']}/references/{imp_id}", headers=AUTH)

        # Generate scenes through PUBLIC endpoint (MockAdapter runs via real Scheduler worker thread)
        gen = client.post(
            f"/campaigns/{camp['id']}/generate-scenes",
            json={"model_id": "flux2-klein-4b-q4", "width": 512, "height": 512, "steps": 4, "seed": 7},
            headers=AUTH,
        )
        assert gen.status_code == 202, gen.text
        # MUST have consumed the immutable snapshot reference even though live product ref was deleted!
        assert gen.json()["reference_asset_ids"] == [imp_id]

        # Wait for real scheduler completion to populate campaign_items automatically
        item = None
        for _ in range(40):
            c_now = client.get(f"/campaigns/{camp['id']}", headers=AUTH).json()
            if c_now["items"] and c_now["items"][0].get("asset_id"):
                item = c_now["items"][0]
                break
            time.sleep(0.1)
        assert item is not None, "Scheduler did not attach completed job asset_id to campaign_item"
        assert item["qa_status"] == "pending"

        # Approval MUST reject pending QA and missing narration/video
        r_pending = client.post(f"/campaigns/{camp['id']}/approve", json={"approved": True}, headers=AUTH)
        assert r_pending.status_code == 400
        assert "not QA-passed" in r_pending.json()["detail"]["message"]

        # Marking QA uncertain forces awaiting_human_review and blocks approval
        client.post(f"/campaigns/{camp['id']}/qa", json={"item_id": item["id"], "status": "uncertain"}, headers=AUTH)
        adv = client.post(f"/campaigns/{camp['id']}/advance", headers=AUTH).json()
        assert adv["status"] == "awaiting_human_review"
        assert client.post(f"/campaigns/{camp['id']}/approve", json={"approved": True}, headers=AUTH).status_code == 400

        # Cancel endpoint succeeds & blocks advance (HTTP 409); resume clears cancel flag
        canc = client.post(f"/campaigns/{camp['id']}/cancel", headers=AUTH).json()
        assert canc["status"] == "cancelled"
        assert client.post(f"/campaigns/{camp['id']}/advance", headers=AUTH).status_code == 409
        resumed = client.post(f"/campaigns/{camp['id']}/resume", headers=AUTH).json()
        assert resumed["cancel_requested"] is False

        # Unapproved campaign export MUST be rejected
        assert client.get(f"/campaigns/{camp['id']}/export?mode=internal", headers=AUTH).status_code == 400
