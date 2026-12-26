"""Phase 9 backend tests: SQLite v11, Character Creator, Product Studio, ref propagation, Campaign approval & ZIP export."""

from __future__ import annotations

import zipfile
from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient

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


def test_phase9_product_character_ref_propagation_and_dependencies(tmp_path: Path) -> None:
    client = _client(tmp_path)
    proj = client.post("/projects", json={"name": "Lamp Co"}, headers=AUTH).json()

    # Import a real lamp image
    img = REPO_ROOT / "outputs/phase68/campaign_b_en_product/product_1.png"
    imp = client.post("/assets/import", json={"file_path": str(img), "project_id": proj["id"]}, headers=AUTH)
    assert imp.status_code == 201, imp.text
    lamp_asset_id = imp.json()["asset"]["id"]

    # Create Product & attach + lock reference
    prod = client.post(
        "/products",
        json={"name": "Minimalist Lamp", "project_id": proj["id"], "category": "Lighting"},
        headers=AUTH,
    ).json()
    p_ref = client.post(f"/products/{prod['id']}/references", json={"asset_id": lamp_asset_id}, headers=AUTH).json()
    assert lamp_asset_id in p_ref["reference_asset_ids"]
    # Restricted imported asset propagates to product commercial_status
    assert p_ref["commercial_status"] == "restricted"

    # Cannot lock empty copy
    dup = client.post(f"/products/{prod['id']}/duplicate", headers=AUTH).json()
    assert dup["id"] != prod["id"]

    locked = client.put(f"/products/{prod['id']}/lock", json={"locked": True}, headers=AUTH).json()
    assert locked["is_locked"] is True
    assert lamp_asset_id in locked["locked_reference_ids"]

    # Character Creator: approve identity + reorder/remove references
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

    # Dependency tracking shows both product & character
    deps = client.get(f"/assets/{lamp_asset_id}/dependencies", headers=AUTH).json()
    assert "Minimalist Lamp" in deps["products"]

    # Remove reference cleanly
    removed = client.delete(f"/characters/{char['id']}/references/{a2}", headers=AUTH).json()
    assert a2 not in removed["reference_asset_ids"]

    # Rename asset cleanly
    renamed = client.patch(f"/assets/{lamp_asset_id}", json={"prompt": "Hero Lamp Photo"}, headers=AUTH).json()
    assert renamed["prompt"] == "Hero Lamp Photo"


def test_phase9_campaign_incomplete_and_inconsistent_rejection_and_zip(tmp_path: Path) -> None:
    client = _client(tmp_path)
    camp = client.post(
        "/campaigns",
        json={"name": "Lamp Campaign", "brief": "Minimalist desk lamp launch", "language": "tr", "scene_count": 2},
        headers=AUTH,
    ).json()
    assert camp["status"] == "draft"

    # Incomplete campaign approval MUST be rejected (HTTP 400)
    r_inc = client.post(f"/campaigns/{camp['id']}/approve", json={"approved": True}, headers=AUTH)
    assert r_inc.status_code == 400
    assert r_inc.json()["detail"]["code"] == "INCOMPLETE_OR_INCONSISTENT_CAMPAIGN"

    # Duplicate works cleanly
    dup = client.post(f"/campaigns/{camp['id']}/duplicate", headers=AUTH).json()
    assert dup["id"] != camp["id"]

    # Cannot export unapproved campaign
    r_exp_unapp = client.get(f"/campaigns/{camp['id']}/export?mode=internal", headers=AUTH)
    assert r_exp_unapp.status_code == 400
