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


def _make_test_png(path: Path, width: int = 32, height: int = 32) -> Path:
    import struct, zlib
    def _chunk(t: bytes, d: bytes) -> bytes:
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    raw = (b"\x00" + b"\x90\x90\x90" * width) * height
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(raw)) + _chunk(b"IEND", b""))
    return path


def _make_test_wav(path: Path, duration_s: float = 0.5, sr: int = 16000) -> Path:
    import wave
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(b"\x00\x00" * int(sr * duration_s))
    return path


def test_phase9_product_character_ref_propagation_and_dependencies(tmp_path: Path) -> None:
    client = _client(tmp_path)
    proj = client.post("/projects", json={"name": "Lamp Co"}, headers=AUTH).json()

    img = _make_test_png(tmp_path / "product_1.png")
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
    ref2 = _make_test_png(tmp_path / "ref_01.png")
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
        img = _make_test_png(tmp_path / "product_1.png")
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


def test_phase9_positive_end_to_end_campaign_zip_export(tmp_path: Path, monkeypatch) -> None:
    """Positive E2E test through public APIs; mocks ONLY inference boundaries (no DB injection)."""
    import io
    import json
    import shutil
    import zipfile
    from studio.adapters.mlx_agents import MlxLmPlanner, MlxVlmReviewer
    from studio.audio.service import AudioExecutionService
    from studio.domain.models import Review, ReviewVerdict

    # Mock ONLY inference boundaries
    def fake_generate_text(self, prompt: str, **kwargs) -> str:
        return json.dumps({
            "scenes": [{"scene_index": 0, "visual_prompt": "Minimalist ceramic lamp on oak desk", "caption": "Sade tasarım"}],
            "ad_copy": "Evinize sıcak bir dokunuş.",
            "narration_script": "Evinize sıcak bir dokunuş katın.",
        })

    def fake_vlm_evaluate(self, brief, shot, asset, **kwargs) -> Review:
        assert kwargs.get("reference_image_paths"), "Expected immutable reference image paths to be passed to VLM QA"
        return Review(
            asset_id=asset.id,
            verdict=ReviewVerdict.PASS,
            issues=[],
            evidence=["Product geometry matches locked reference"],
            suggested_changes=[],
            reviewer_model="mock-vlm",
        )

    def fake_synthesize_tts(self, text: str, **kwargs):
        # Write a real existing WAV through AudioStore so /assemble-video & /export verify real bytes
        src_wav = _make_test_wav(tmp_path / "e2e_src.wav", 0.5)
        dest_dir = self.scheduler.settings.assets_dir / "audio"
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_wav = dest_dir / "e2e_narration.wav"
        shutil.copy2(src_wav, dest_wav)
        import hashlib
        real_sha = hashlib.sha256(dest_wav.read_bytes()).hexdigest()
        rec = self.repo.audio.create_audio_asset({
            "id": "e2e-audio-1",
            "script_text": text,
            "language": kwargs.get("language", "tr"),
            "model_id": kwargs.get("model_id", "chatterbox-mtl-v3"),
            "model_revision": "test",
            "relative_path": "audio/e2e_narration.wav",
            "sha256": real_sha,
            "duration_s": 2.0,
            "sample_rate": 24000,
            "channels": 1,
            "format": "wav",
            "byte_size": dest_wav.stat().st_size,
            "inference_s": 0.1,
            "rtf": 0.05,
            "commercial_status": "allowed",
            "approved": False,
        })
        return rec

    monkeypatch.setattr(MlxLmPlanner, "generate_text", fake_generate_text)
    monkeypatch.setattr(MlxVlmReviewer, "evaluate", fake_vlm_evaluate)
    monkeypatch.setattr(AudioExecutionService, "synthesize_tts", fake_synthesize_tts)

    with _client(tmp_path) as client:
        # 1. Import product reference & lock (imported asset is commercial_status=restricted)
        img = _make_test_png(tmp_path / "product_1.png")
        imp_id = client.post("/assets/import", json={"file_path": str(img)}, headers=AUTH).json()["asset"]["id"]
        prod = client.post("/products", json={"name": "Oak Desk Lamp"}, headers=AUTH).json()
        client.post(f"/products/{prod['id']}/references", json={"asset_id": imp_id}, headers=AUTH)
        client.put(f"/products/{prod['id']}/lock", json={"locked": True}, headers=AUTH)

        # 2. Create campaign (captures immutable snapshot)
        camp = client.post(
            "/campaigns",
            json={"name": "TR Lamp Launch", "brief": "Oak desk lamp campaign", "language": "tr", "scene_count": 1, "product_id": prod["id"]},
            headers=AUTH,
        ).json()

        # 3. Plan storyboard via public API (empty JSON body works!)
        planned = client.post(f"/campaigns/{camp['id']}/plan", json={}, headers=AUTH)
        assert planned.status_code == 200, planned.text
        assert planned.json()["storyboard"][0]["visual_prompt"] == "Minimalist ceramic lamp on oak desk"

        # 4. Generate scenes via public API -> real Scheduler worker thread attaches asset_id
        gen = client.post(f"/campaigns/{camp['id']}/generate-scenes", json={}, headers=AUTH)
        assert gen.status_code == 202, gen.text
        item = None
        for _ in range(40):
            c_now = client.get(f"/campaigns/{camp['id']}", headers=AUTH).json()
            if c_now["items"] and c_now["items"][0].get("asset_id"):
                item = c_now["items"][0]
                break
            time.sleep(0.1)
        assert item is not None

        # 5. Real reference-based VLM QA path (exercises MlxVlmReviewer(assets_dir=...) & ShotSpec(index=...))
        qa = client.post(f"/campaigns/{camp['id']}/qa", json={"item_id": item["id"], "run_vlm": True}, headers=AUTH)
        assert qa.status_code == 200, qa.text
        assert qa.json()["qa_status"] == "passed"

        # 6. Narrate via public API (exercises AudioExecutionService.synthesize_tts args)
        narr = client.post(f"/campaigns/{camp['id']}/narrate", json={}, headers=AUTH)
        assert narr.status_code == 201, narr.text
        assert narr.json()["audio_asset_id"] == "e2e-audio-1"

        # 7. Assemble REAL MP4 via LGPL FFmpeg 7.1.1 VideoToolbox + mov_text subtitles
        vid = client.post(f"/campaigns/{camp['id']}/assemble-video", json={"scene_duration_s": 2.0, "quality": "720p"}, headers=AUTH)
        assert vid.status_code == 201, vid.text
        assert vid.json()["video_render_id"] is not None

        # 8. Approve complete campaign (exercises VideoStore.get_render() & disk existence checks!)
        app_res = client.post(f"/campaigns/{camp['id']}/approve", json={"approved": True}, headers=AUTH)
        assert app_res.status_code == 200, app_res.text
        assert app_res.json()["approval_state"]["approved"] is True

        # 9. Internal ZIP export succeeds with manifest.json, image, audio, video & copy
        exp_int = client.get(f"/campaigns/{camp['id']}/export?mode=internal", headers=AUTH)
        assert exp_int.status_code == 200, exp_int.text
        with zipfile.ZipFile(io.BytesIO(exp_int.content)) as zf:
            names = zf.namelist()
            assert "manifest.json" in names
            assert any(n.startswith("images/") for n in names)
            assert any(n.startswith("audio/") for n in names)
            assert any(n.startswith("video/") and n.endswith(".mp4") for n in names)
            assert "copy/ad_copy.txt" in names
            assert "copy/narration_script.txt" in names

        # 10. Commercial ZIP export MUST be blocked (HTTP 403) because locked product ref was restricted!
        exp_com = client.get(f"/campaigns/{camp['id']}/export?mode=commercial", headers=AUTH)
        assert exp_com.status_code == 403

        # 11. Per-scene regeneration enforces bounded retry limit (max 3 -> HTTP 409)
        for expected_retry in (1, 2, 3):
            reg = client.post(
                f"/campaigns/{camp['id']}/items/{item['id']}/regenerate",
                json={"model_id": "flux2-klein-4b-q4", "width": 512, "height": 512, "steps": 4},
                headers=AUTH,
            )
            assert reg.status_code == 202, reg.text
            assert reg.json()["retries"] == expected_retry
        reg_over = client.post(
            f"/campaigns/{camp['id']}/items/{item['id']}/regenerate",
            json={"model_id": "flux2-klein-4b-q4", "width": 512, "height": 512, "steps": 4},
            headers=AUTH,
        )
        assert reg_over.status_code == 409
        assert reg_over.json()["detail"]["code"] == "RETRY_LIMIT_EXCEEDED"

