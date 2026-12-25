"""Unit and integration tests for M2 core backend."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from studio.adapters.mflux import MfluxAdapter
from studio.adapters.mock import MockAdapter
from studio.api.app import create_app
from studio.config import Settings
from studio.domain.models import GenerationRequest, Job, JobStatus
from studio.storage.assets import PathSecurityError, safe_resolve
from studio.storage.repository import Repository


def _make_settings(tmp_path: Path, **overrides) -> Settings:
    params = {
        "data_dir": tmp_path / "data",
        "cache_dir": tmp_path / "cache",
        "session_token": "test-token-not-secret-123",
        "worker_mode": "mock",
        "min_free_disk_gb": 0.01,
    }
    params.update(overrides)
    return Settings(**params)


def _auth_headers(token: str = "test-token-not-secret-123") -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_path_traversal_blocked(tmp_path: Path) -> None:
    root = tmp_path / "assets"
    root.mkdir()
    assert safe_resolve(root, "ab/file.png") == (root / "ab" / "file.png").resolve()
    with pytest.raises(PathSecurityError):
        safe_resolve(root, "../secret.txt")
    with pytest.raises(PathSecurityError):
        safe_resolve(root, "/etc/passwd")
    with pytest.raises(PathSecurityError):
        safe_resolve(root, "ab/../../outside.png")


def test_generation_request_validation() -> None:
    req = GenerationRequest(prompt="  a mug  ", width=512, height=512, steps=9, seed=42)
    assert req.prompt == "a mug"
    with pytest.raises(ValueError):
        GenerationRequest(prompt="   ")
    with pytest.raises(ValueError):
        GenerationRequest(prompt="ok", width=500, height=512)


def test_restart_recovery_marks_running_as_interrupted(tmp_path: Path) -> None:
    repo = Repository(tmp_path / "studio.sqlite")
    try:
        job, created = repo.create_job(
            Job(status=JobStatus.RUNNING, request={"prompt": "test", "model_id": "z-image-turbo-q4"})
        )
        assert created is True
        recovered = repo.recover_interrupted_jobs()
        assert recovered == 1
        after = repo.get_job(job.id)
        assert after is not None
        assert after.status == JobStatus.INTERRUPTED
        assert after.error_code == "RESTART_INTERRUPTED"
        resumed = repo.resume_job(job.id)
        assert resumed is not None
        assert resumed.status == JobStatus.QUEUED
    finally:
        repo.close()


def test_api_auth_required_and_health_public(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path), adapter=MockAdapter())
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/models").status_code == 401
        assert client.get("/models", headers=_auth_headers("wrong")).status_code == 401
        resp = client.get("/models", headers=_auth_headers())
        assert resp.status_code == 200
        models = {m["id"]: m for m in resp.json()}
        assert models["z-image-turbo-q4"]["commercial_status"] == "allowed"
        assert models["chatr-omni-2.1-mlx-4bit"]["commercial_status"] == "restricted"


def test_generate_approve_and_commercial_gate(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path), adapter=MockAdapter(delay_s=0.05))
    with TestClient(app) as client:
        # Allowed model -> succeeds and allows commercial export approval.
        gen = client.post(
            "/jobs/generate",
            headers=_auth_headers(),
            json={
                "model_id": "z-image-turbo-q4",
                "prompt": "ceramic mug",
                "idempotency_key": "idem-1",
            },
        )
        assert gen.status_code == 202
        job_id = gen.json()["job"]["id"]
        assert gen.json()["created"] is True

        # Idempotent retry returns the same job.
        dup = client.post(
            "/jobs/generate",
            headers=_auth_headers(),
            json={
                "model_id": "z-image-turbo-q4",
                "prompt": "ceramic mug",
                "idempotency_key": "idem-1",
            },
        )
        assert dup.status_code == 202
        assert dup.json()["job"]["id"] == job_id
        assert dup.json()["created"] is False

        asset_id = _wait_for_job(client, job_id)["asset_id"]
        assert asset_id is not None

        file_resp = client.get(f"/assets/{asset_id}/file", headers=_auth_headers())
        assert file_resp.status_code == 200
        assert file_resp.content.startswith(b"\x89PNG\r\n\x1a\n")

        approve_ok = client.post(
            f"/assets/{asset_id}/approve",
            headers=_auth_headers(),
            json={"approved": True, "commercial_export_requested": True},
        )
        assert approve_ok.status_code == 200

        # Research-only / unknown commercial asset -> internal preview works, commercial export BLOCKED (403).
        from studio.domain.models import Asset, CommercialStatus
        from studio.storage.assets import make_asset_relative_path, safe_resolve

        unknown_id = "unknown-license-test-asset"
        rel = make_asset_relative_path(unknown_id, ".png")
        out_file = safe_resolve(app.state.settings.assets_dir, rel)
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_bytes(file_resp.content)
        app.state.repo.create_asset(
            Asset(
                id=unknown_id,
                relative_path=rel,
                sha256="0" * 64,
                byte_size=len(file_resp.content),
                width=16,
                height=16,
                prompt="research-only sample",
                seed=1,
                model_id="chatr-omni-2.1-mlx-4bit",
                model_revision="unpinned",
                synthetic_label=True,
                commercial_status=CommercialStatus.UNKNOWN,
            )
        )

        # Internal preview & internal export remain available with license headers.
        preview_resp = client.get(f"/assets/{unknown_id}/file", headers=_auth_headers())
        assert preview_resp.status_code == 200
        assert preview_resp.headers["x-commercial-status"] == "unknown"
        internal_export = client.get(
            f"/assets/{unknown_id}/export?mode=internal", headers=_auth_headers()
        )
        assert internal_export.status_code == 200

        # Commercial export and commercial approval are both BLOCKED (403).
        comm_export_blocked = client.get(
            f"/assets/{unknown_id}/export?mode=commercial", headers=_auth_headers()
        )
        assert comm_export_blocked.status_code == 403
        assert comm_export_blocked.json()["detail"]["code"] == "COMMERCIAL_EXPORT_BLOCKED"

        blocked = client.post(
            f"/assets/{unknown_id}/approve",
            headers=_auth_headers(),
            json={"approved": True, "commercial_export_requested": True},
        )
        assert blocked.status_code == 403
        assert blocked.json()["detail"]["code"] == "COMMERCIAL_EXPORT_BLOCKED"


def test_cancel_running_job(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path), adapter=MockAdapter(delay_s=2.0))
    with TestClient(app) as client:
        gen = client.post(
            "/jobs/generate",
            headers=_auth_headers(),
            json={"model_id": "z-image-turbo-q4", "prompt": "slow render"},
        )
        job_id = gen.json()["job"]["id"]
        time.sleep(0.15)
        cancel = client.post(f"/jobs/{job_id}/cancel", headers=_auth_headers())
        assert cancel.status_code == 200
        final = _wait_for_job(client, job_id, terminal={"cancelled", "failed", "succeeded"})
        assert final["status"] == "cancelled"


def test_admission_model_unavailable_and_disk_full(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path, min_free_disk_gb=0.01), adapter=MockAdapter())
    with TestClient(app) as client:
        missing = client.post(
            "/jobs/generate",
            headers=_auth_headers(),
            json={"model_id": "does-not-exist", "prompt": "test"},
        )
        assert missing.status_code == 400
        assert missing.json()["detail"]["code"] == "MODEL_UNAVAILABLE"

    disk_app = create_app(
        _make_settings(tmp_path / "disk", min_free_disk_gb=999999.0),
        adapter=MockAdapter(),
    )
    with TestClient(disk_app) as client:
        full = client.post(
            "/jobs/generate",
            headers=_auth_headers(),
            json={"model_id": "z-image-turbo-q4", "prompt": "test"},
        )
        assert full.status_code == 507
        assert full.json()["detail"]["code"] == "DISK_FULL"


def test_character_creation_and_listing(tmp_path: Path) -> None:
    app = create_app(_make_settings(tmp_path), adapter=MockAdapter())
    with TestClient(app) as client:
        created = client.post(
            "/characters",
            headers=_auth_headers(),
            json={"name": "Mira (synthetic)", "style": "editorial natural light"},
        )
        assert created.status_code == 201
        assert created.json()["is_synthetic"] is True
        items = client.get("/characters", headers=_auth_headers()).json()
        assert len(items) == 1


@pytest.mark.skipif(
    os.getenv("STUDIO_RUN_REAL_MODEL_TESTS") != "1",
    reason="Real model smoke test is opt-in (STUDIO_RUN_REAL_MODEL_TESTS=1)",
)
def test_real_mflux_worker_smoke(tmp_path: Path) -> None:
    app = create_app(
        _make_settings(tmp_path, worker_mode="mflux"),
        adapter=MfluxAdapter(),
    )
    with TestClient(app) as client:
        gen = client.post(
            "/jobs/generate",
            headers=_auth_headers(),
            json={
                "model_id": "z-image-turbo-q4",
                "prompt": "A ceramic coffee mug on a wooden table, natural window light",
                "width": 512,
                "height": 512,
                "steps": 9,
                "seed": 42,
            },
        )
        assert gen.status_code == 202
        final = _wait_for_job(client, gen.json()["job"]["id"], timeout_s=120.0)
        assert final["status"] == "succeeded"
        assert final["asset_id"] is not None


def _wait_for_job(
    client: TestClient,
    job_id: str,
    *,
    terminal: set[str] | None = None,
    timeout_s: float = 5.0,
) -> dict:
    done_states = terminal or {"succeeded", "failed", "cancelled", "interrupted"}
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        resp = client.get(f"/jobs/{job_id}", headers=_auth_headers())
        assert resp.status_code == 200
        data = resp.json()
        if data["status"] in done_states:
            return data
        time.sleep(0.05)
    raise AssertionError(f"Job {job_id} did not reach terminal state within {timeout_s}s")
