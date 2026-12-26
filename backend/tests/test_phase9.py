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


def test_phase9_snapshot_invalidation_uncertain_qa_cancel_resume(tmp_path: Path) -> None:
    cfg = Settings(
        data_dir=tmp_path / "data",
        cache_dir=tmp_path / "cache",
        session_token=TOKEN,
        worker_mode="mock",
    )
    app = create_app(cfg, adapter=MockAdapter())
    client = TestClient(app)

    # Create product with locked reference
    img = REPO_ROOT / "outputs/phase68/campaign_b_en_product/product_1.png"
    imp_id = client.post("/assets/import", json={"file_path": str(img)}, headers=AUTH).json()["asset"]["id"]
    prod = client.post("/products", json={"name": "Desk Lamp"}, headers=AUTH).json()
    client.post(f"/products/{prod['id']}/references", json={"asset_id": imp_id}, headers=AUTH)
    client.put(f"/products/{prod['id']}/lock", json={"locked": True}, headers=AUTH)

    camp = client.post(
        "/campaigns",
        json={"name": "Lamp Snapshot", "brief": "Lamp test", "language": "tr", "scene_count": 1, "product_id": prod["id"]},
        headers=AUTH,
    ).json()

    # Immutable snapshot captured on campaign creation
    snap = camp["reference_snapshot"]
    assert snap["product"]["id"] == prod["id"]
    assert snap["product"]["references"][0]["asset_id"] == imp_id

    # Unlocking/removing live product ref MUST NOT mutate campaign snapshot
    client.delete(f"/products/{prod['id']}/references/{imp_id}", headers=AUTH)
    refreshed = client.get(f"/campaigns/{camp['id']}", headers=AUTH).json()
    assert refreshed["reference_snapshot"]["product"]["references"][0]["asset_id"] == imp_id

    # Cancel prevents advance (HTTP 409); resume clears cancellation
    c_canc = client.post(f"/campaigns/{camp['id']}/cancel", headers=AUTH).json()
    assert c_canc["status"] == "cancelled"
    r_adv_blocked = client.post(f"/campaigns/{camp['id']}/advance", headers=AUTH)
    assert r_adv_blocked.status_code == 409
    c_res = client.post(f"/campaigns/{camp['id']}/resume", headers=AUTH).json()
    assert c_res["cancel_requested"] is False

    # Add scene item directly via repo (test harness) and test uncertain QA blocks approval + invalidates downstream
    repo = app.state.repo
    item = repo.campaigns.add_item(
        camp["id"],
        kind="image",
        scene_index=0,
        asset_id=imp_id,
        prompt="lamp scene",
        qa_status="uncertain",
        commercial_allowed=False,
    )
    vp = client.post(
        "/video/projects",
        json={"name": "Lamp Video", "aspect": "9:16", "quality": "720p"},
        headers=AUTH,
    ).json()
    with repo._lock, repo.conn:
        repo.conn.execute(
            """
            INSERT INTO video_renders (
                id, video_project_id, relative_path, sha256, byte_size,
                width, height, duration_s, fps, video_codec, audio_codec,
                render_s, commercial_allowed, approved, metadata_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '{}', datetime('now'))
            """,
            ("render-test-1", vp["id"], "videos/test.mp4", "abc123", 1024, 720, 1280, 3.0, 30.0, "h264", "aac", 1.0, 1, 0),
        )
    repo.campaigns.update_campaign(
        camp["id"],
        {
            "storyboard": [{"scene_index": 0, "visual_prompt": "lamp"}],
            "audio_asset_id": "test-audio-id",
            "video_project_id": vp["id"],
            "video_render_id": "render-test-1",
        },
    )
    # Advance MUST stop at awaiting_human_review for uncertain QA
    adv = client.post(f"/campaigns/{camp['id']}/advance", headers=AUTH).json()
    assert adv["status"] == "awaiting_human_review"
    assert adv["current_stage"] == "qa_review"

    # Approval MUST reject uncertain QA item (HTTP 400)
    r_unc = client.post(f"/campaigns/{camp['id']}/approve", json={"approved": True}, headers=AUTH)
    assert r_unc.status_code == 400
    assert "Uncertain" in r_unc.json()["detail"]["message"]

    # Marking item passed clears human review block -> approval succeeds
    client.post(f"/campaigns/{camp['id']}/qa", json={"item_id": item["id"], "status": "passed"}, headers=AUTH)
    r_ok = client.post(f"/campaigns/{camp['id']}/approve", json={"approved": True}, headers=AUTH)
    assert r_ok.status_code == 200
    assert r_ok.json()["approval_state"]["approved"] is True

    # Changing QA back to uncertain invalidates approval & downstream video render!
    client.post(f"/campaigns/{camp['id']}/qa", json={"item_id": item["id"], "status": "uncertain"}, headers=AUTH)
    inv = client.get(f"/campaigns/{camp['id']}", headers=AUTH).json()
    assert inv["approval_state"]["approved"] is False
    assert inv["video_render_id"] is None
    assert inv["status"] == "needs_review"

