"""Phase 2 P0/P1 remediation regression and edge-case tests."""

from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from studio.adapters.base import AdapterCancelledError, AdapterError
from studio.adapters.mflux import MfluxAdapter
from studio.adapters.mlx_agents import _extract_json_block, run_cancellable_cli
from studio.adapters.mock import MockAdapter
from studio.api.app import create_app
from studio.config import Settings
from studio.domain.models import GenerationRequest, Job, JobStatus, WorkflowRun
from studio.storage.downloads import compute_snapshot_checksum
from studio.storage.repository import Repository

TOKEN = "phase2-test-token-123"
HEADERS = {"Authorization": f"Bearer {TOKEN}"}


def _settings(tmp_path: Path, **overrides) -> Settings:
    params = {
        "data_dir": tmp_path / "data",
        "cache_dir": tmp_path / "cache",
        "session_token": TOKEN,
        "worker_mode": "mock",
        "min_free_disk_gb": 0.01,
    }
    params.update(overrides)
    return Settings(**params)


def test_registry_contains_all_active_models(tmp_path: Path) -> None:
    app = create_app(_settings(tmp_path), adapter=MockAdapter())
    with TestClient(app) as client:
        models = {m["id"]: m for m in client.get("/models", headers=HEADERS).json()}
        for required in [
            "z-image-turbo-q4",
            "flux2-klein-4b-q4",
            "qwen3-4b-4bit",
            "qwen2.5-vl-7b-4bit",
        ]:
            assert required in models
            assert models[required]["commercial_status"] == "allowed"
            assert models[required]["revision"] != "unpinned"
        assert models["qwen3-8b-4bit"]["commercial_status"] == "allowed"
        assert models["qwen3-8b-4bit"]["revision"] != "unpinned"
        assert models["chatr-omni-2.1-mlx-4bit"]["commercial_status"] == "restricted"


def test_mflux_adapter_routes_every_architecture_explicitly(tmp_path: Path) -> None:
    repo = Repository(tmp_path / "studio.sqlite")
    try:
        adapter = MfluxAdapter()
        out = tmp_path / "out.png"
        src = tmp_path / "src.png"
        src.write_bytes(b"png")

        z_model = repo.get_model("z-image-turbo-q4")
        f_model = repo.get_model("flux2-klein-4b-q4")
        c_model = repo.get_model("chatr-omni-2.1-mlx-4bit")
        assert z_model and f_model and c_model

        # Z-Image text-to-image -> z-image-turbo CLI
        cmd_z, _ = adapter.build_command(
            z_model,
            GenerationRequest(model_id=z_model.id, prompt="mug", width=512, height=512, steps=9),
            out,
            resolve_executable=False,
        )
        assert cmd_z[0] == "mflux-generate-z-image-turbo"
        assert "--base-model" in cmd_z and "z-image-turbo" in cmd_z

        # Z-Image edit -> explicitly rejected
        with pytest.raises(AdapterError) as exc_info:
            adapter.build_command(
                z_model,
                GenerationRequest(model_id=z_model.id, prompt="edit"),
                out,
                source_image_path=src,
                resolve_executable=False,
            )
        assert exc_info.value.code == "UNSUPPORTED_CAPABILITY"

        # FLUX.2 text-to-image -> flux2 CLI (NOT z-image-turbo!)
        cmd_f_t2i, _ = adapter.build_command(
            f_model,
            GenerationRequest(model_id=f_model.id, prompt="chair", width=512, height=512, steps=4),
            out,
            resolve_executable=False,
        )
        assert cmd_f_t2i[0] == "mflux-generate-flux2"
        assert "flux2-klein-4b" in cmd_f_t2i

        # FLUX.2 edit -> flux2-edit CLI with --image-paths
        cmd_f_edit, _ = adapter.build_command(
            f_model,
            GenerationRequest(model_id=f_model.id, prompt="sunset", width=512, height=512, steps=4),
            out,
            source_image_path=src,
            resolve_executable=False,
        )
        assert cmd_f_edit[0] == "mflux-generate-flux2-edit"
        assert "--image-paths" in cmd_f_edit

        # ChatR Omni 2.1 routes explicitly to qwen-2.1 CLI (verified offline in Phase 6.4B)
        cmd_c, _ = adapter.build_command(
            c_model,
            GenerationRequest(model_id=c_model.id, prompt="test", width=512, height=512, steps=8),
            out,
            resolve_executable=False,
        )
        assert cmd_c[0] == "mflux-generate-qwen-2.1"

        # Truly unverified architecture -> explicitly rejected
        fake_model = c_model.model_copy(update={"id": "fake-unverified", "architecture": "unverified-future-arch"})
        with pytest.raises(AdapterError) as exc_c:
            adapter.build_command(
                fake_model,
                GenerationRequest(model_id=fake_model.id, prompt="test"),
                out,
                resolve_executable=False,
            )
        assert exc_c.value.code == "UNSUPPORTED_ARCHITECTURE"
    finally:
        repo.close()


def test_admission_enforces_constraints_and_unsupported_models(tmp_path: Path) -> None:
    app = create_app(_settings(tmp_path), adapter=MockAdapter())
    with TestClient(app) as client:
        # Unverified / unsupported architecture rejected at API admission time
        with app.state.repo._lock, app.state.repo.conn:
            app.state.repo.conn.execute(
                "INSERT INTO models (id, repo, revision, runtime, architecture, capabilities, quantization, disk_bytes, license, commercial_status, validation_status, schema_version, created_at, updated_at) "
                "VALUES ('fake-arch', 'org/fake', 'unpinned', 'mflux', 'unknown-arch', '[\"text-to-image\"]', 'q4', 1024, 'unknown', 'unknown', 'experimental', 1, '2026-01-01T00:00:00+00:00', '2026-01-01T00:00:00+00:00')"
            )
        bad_arch = client.post(
            "/jobs/generate",
            headers=HEADERS,
            json={"model_id": "fake-arch", "prompt": "test"},
        )
        assert bad_arch.status_code == 400
        assert bad_arch.json()["detail"]["code"] == "UNSUPPORTED_ARCHITECTURE"

        # Excessive resolution rejected for Z-Image Q4 (safe max 1024x1024)
        big = client.post(
            "/jobs/generate",
            headers=HEADERS,
            json={"model_id": "z-image-turbo-q4", "prompt": "test", "width": 2048, "height": 2048},
        )
        assert big.status_code == 400
        assert big.json()["detail"]["code"] == "CONSTRAINT_EXCEEDED"

        # Excessive steps rejected for FLUX.2 Klein 4B (safe max 12)
        many_steps = client.post(
            "/jobs/generate",
            headers=HEADERS,
            json={"model_id": "flux2-klein-4b-q4", "prompt": "test", "steps": 30},
        )
        assert many_steps.status_code == 400
        assert many_steps.json()["detail"]["code"] == "CONSTRAINT_EXCEEDED"


def test_global_resource_lock_prevents_overlap(tmp_path: Path) -> None:
    app = create_app(_settings(tmp_path), adapter=MockAdapter(delay_s=0.01))
    scheduler = app.state.scheduler
    events: list[str] = []
    lock = threading.Lock()

    def hold_slot(name: str, hold_s: float) -> None:
        with scheduler.acquire_heavy_slot(owner=name):
            with lock:
                events.append(f"enter:{name}")
            time.sleep(hold_s)
            with lock:
                events.append(f"exit:{name}")

    t1 = threading.Thread(target=hold_slot, args=("planner", 0.15))
    t2 = threading.Thread(target=hold_slot, args=("generator", 0.05))
    t1.start()
    time.sleep(0.03)
    t2.start()
    t1.join()
    t2.join()

    assert events == ["enter:planner", "exit:planner", "enter:generator", "exit:generator"]


def test_run_cancellable_cli_terminates_subprocess() -> None:
    cancel = threading.Event()

    def trigger() -> None:
        time.sleep(0.15)
        cancel.set()

    threading.Thread(target=trigger, daemon=True).start()
    with pytest.raises(AdapterCancelledError):
        run_cancellable_cli(
            [sys.executable, "-c", "import time; time.sleep(10)"],
            timeout_s=10,
            cancel_event=cancel,
        )


def test_restart_recovery_recovers_jobs_and_workflows(tmp_path: Path) -> None:
    repo = Repository(tmp_path / "studio.sqlite")
    try:
        job, _ = repo.create_job(
            Job(status=JobStatus.RUNNING, request={"prompt": "x", "model_id": "z-image-turbo-q4"})
        )
        run = repo.create_workflow_run(
            WorkflowRun(brief="Active campaign", status="running", retry_count=0, max_retries=2)
        )
        count = repo.recover_interrupted_jobs()
        assert count == 2
        assert repo.get_job(job.id).status == JobStatus.INTERRUPTED  # type: ignore[union-attr]
        assert repo.get_workflow_run(run.id).status == "interrupted"  # type: ignore[union-attr]
    finally:
        repo.close()


def test_cancelled_workflow_cannot_revert_and_busy_returns_409(tmp_path: Path) -> None:
    repo = Repository(tmp_path / "studio.sqlite")
    try:
        run = repo.create_workflow_run(
            WorkflowRun(brief="Cancel test", status="running", retry_count=0, max_retries=2)
        )
        repo.update_workflow_run(run.id, status="cancelled", retry_count=0)
        after = repo.update_workflow_run(run.id, status="awaiting_human_review", retry_count=1)
        assert after is not None
        assert after.status == "cancelled"
    finally:
        repo.close()

    # Slow mock adapter lets us test 409 WORKFLOW_BUSY + cancel endpoint end-to-end.
    app = create_app(_settings(tmp_path / "api"), adapter=MockAdapter(delay_s=1.0))
    with TestClient(app) as client:
        r1 = client.post(
            "/workflows/run",
            headers=HEADERS,
            json={"brief": "Slow workflow", "shot_count": 2},
        )
        assert r1.status_code == 202
        run_id = r1.json()["workflow_run"]["id"]

        r2 = client.post(
            "/workflows/run",
            headers=HEADERS,
            json={"brief": "Concurrent workflow", "shot_count": 1},
        )
        assert r2.status_code == 409
        assert r2.json()["detail"]["code"] == "WORKFLOW_BUSY"

        cancel = client.post(f"/workflows/{run_id}/cancel", headers=HEADERS)
        assert cancel.status_code == 200
        assert cancel.json()["status"] == "cancelled"

        # Wait briefly and verify cancelled did NOT revert.
        time.sleep(0.35)
        check = client.get(f"/workflows/{run_id}", headers=HEADERS).json()
        assert check["status"] == "cancelled"


def test_delete_endpoints_and_disk_cleanup(tmp_path: Path) -> None:
    app = create_app(_settings(tmp_path), adapter=MockAdapter(delay_s=0.02))
    with TestClient(app) as client:
        gen = client.post(
            "/jobs/generate",
            headers=HEADERS,
            json={"model_id": "z-image-turbo-q4", "prompt": "delete me"},
        )
        job_id = gen.json()["job"]["id"]
        asset_id = None
        for _ in range(100):
            j = client.get(f"/jobs/{job_id}", headers=HEADERS).json()
            if j["status"] == "succeeded":
                asset_id = j["asset_id"]
                break
            time.sleep(0.05)
        assert asset_id is not None

        assert client.delete(f"/assets/{asset_id}", headers=HEADERS).status_code == 200
        assert client.get(f"/assets/{asset_id}", headers=HEADERS).status_code == 404
        assert client.delete(f"/jobs/{job_id}", headers=HEADERS).status_code == 200
        assert client.get(f"/jobs/{job_id}", headers=HEADERS).status_code == 404


def test_model_download_validation_and_checksum(tmp_path: Path) -> None:
    snap = tmp_path / "snap"
    snap.mkdir()
    (snap / "config.json").write_text('{"ok": true}')
    (snap / "weights.bin").write_bytes(b"abc123")
    c1 = compute_snapshot_checksum(snap)
    c2 = compute_snapshot_checksum(snap)
    assert c1 == c2 and len(c1) == 64

    app = create_app(_settings(tmp_path), adapter=MockAdapter())
    with TestClient(app) as client:
        # Unpinned revision refused explicitly
        with app.state.repo._lock, app.state.repo.conn:
            app.state.repo.conn.execute(
                "INSERT OR IGNORE INTO models (id, repo, revision, runtime, architecture, capabilities, quantization, disk_bytes, license, commercial_status, validation_status, schema_version, created_at, updated_at) "
                "VALUES ('unpinned-test-model', 'org/unpinned', 'unpinned', 'mflux', 's3-dit-z-image-turbo', '[\"text-to-image\"]', 'q4', 1024, 'unknown', 'unknown', 'experimental', 1, '2026-01-01T00:00:00+00:00', '2026-01-01T00:00:00+00:00')"
            )
        unpinned = client.post(
            "/models/download",
            headers=HEADERS,
            json={"model_id": "unpinned-test-model"},
        )
        assert unpinned.status_code == 400
        assert unpinned.json()["detail"]["code"] == "UNPINNED_REVISION"

        # Unknown model -> 404
        missing = client.post(
            "/models/download",
            headers=HEADERS,
            json={"model_id": "nope"},
        )
        assert missing.status_code == 404

        # Disk admission check refuses when insufficient space
        low_disk_app = create_app(
            _settings(tmp_path / "low", min_free_disk_gb=999999.0),
            adapter=MockAdapter(),
        )
        with TestClient(low_disk_app) as low_client:
            # Test a model that isn't cached locally (q6)
            disk_full = low_client.post(
                "/models/download",
                headers=HEADERS,
                json={"model_id": "z-image-turbo-q6"},
            )
            assert disk_full.status_code == 507
            assert disk_full.json()["detail"]["code"] == "DISK_FULL"


def test_extract_json_block_variants() -> None:
    assert _extract_json_block('```json\n[{"a": 1}]\n```') == '[{"a": 1}]'
    assert _extract_json_block('noise prefix {"verdict": "pass"} trailing') == '{"verdict": "pass"}'
    assert _extract_json_block('text [{"x": 2}] end') == '[{"x": 2}]'
