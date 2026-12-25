"""Tests for M3.1 Model Hub 2.0: Adapter SDK v1.0, HF discovery, compatibility, download lifecycle."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from studio.adapters.mock import MockAdapter
from studio.adapters.sdk import (
    ADAPTER_SDK_VERSION,
    CompatibilityStatus,
    build_default_adapter_registry,
)
from studio.api.app import create_app
from studio.config import Settings
from studio.domain.models import ModelDownloadJob, ModelDownloadStatus
from studio.hub.discovery import parse_hf_model_entry

TOKEN = "hub-test-token-123"
HEADERS = {"Authorization": f"Bearer {TOKEN}"}


def _settings(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        cache_dir=tmp_path / "cache",
        session_token=TOKEN,
        worker_mode="mock",
        min_free_disk_gb=0.01,
    )


def test_adapter_sdk_capability_discovery() -> None:
    reg = build_default_adapter_registry()
    t2i = reg.find_for_capability("text-to-image")
    assert {d.id for d in t2i} == {"mflux-z-image-turbo", "mflux-flux2-klein-4b"}
    edits = reg.find_for_capability("image-edit")
    assert [d.id for d in edits] == ["mflux-flux2-klein-4b"]
    reviews = reg.find_for_capability("character-consistency")
    assert [d.id for d in reviews] == ["mlx-vlm-reviewer"]
    reward = reg.find_for_architecture("photoagent-ugc-reward-7b-gguf")
    assert reward is not None and isinstance(reward.installed, bool)


def test_hf_entry_never_assumes_arbitrary_repo_is_executable() -> None:
    reg = build_default_adapter_registry()

    random_repo = parse_hf_model_entry(
        {"id": "someone/random-model-v1", "sha": "abc123", "tags": ["license:mit"]},
        reg,
    )
    assert random_repo["compatibility_status"] == CompatibilityStatus.UNSUPPORTED.value
    assert random_repo["executable"] is False

    chatr = parse_hf_model_entry(
        {"id": "VisualInference/ChatR-Omni-Image-2.1-Uncensored-MLX-4bit", "sha": "2f02ad87", "tags": ["license:other"]},
        reg,
    )
    assert chatr["compatibility_status"] == CompatibilityStatus.EXPERIMENTAL.value
    assert chatr["executable"] is False

    gguf = parse_hf_model_entry(
        {"id": "prithivMLmods/PhotoAgent-UGC-Reward-7B-GGUF", "sha": "d62a7a64", "tags": ["license:mit", "gguf"]},
        reg,
    )
    assert gguf["compatibility_status"] == CompatibilityStatus.UNSUPPORTED.value
    assert gguf["executable"] is False

    z_img = parse_hf_model_entry(
        {"id": "mflux-community/z-image-turbo-mflux-q4", "sha": "f427e257", "tags": ["license:apache-2.0"]},
        reg,
    )
    assert z_img["compatibility_status"] == CompatibilityStatus.SUPPORTED.value
    assert z_img["executable"] is True


def test_hub_endpoints_and_model_status_classification(tmp_path: Path) -> None:
    app = create_app(_settings(tmp_path), adapter=MockAdapter())
    with TestClient(app) as client:
        adapters = client.get("/hub/adapters", headers=HEADERS).json()
        assert adapters["sdk_version"] == ADAPTER_SDK_VERSION
        assert len(adapters["adapters"]) >= 5

        edit_adapters = client.get("/hub/adapters?capability=image-edit", headers=HEADERS).json()
        assert [a["id"] for a in edit_adapters["adapters"]] == ["mflux-flux2-klein-4b"]

        statuses = {m["id"]: m for m in client.get("/models/status", headers=HEADERS).json()}
        assert statuses["z-image-turbo-q4"]["compatibility_status"] in {"installed", "supported"}
        assert statuses["chatr-omni-2.1-mlx-4bit"]["compatibility_status"] == "experimental"
        assert statuses["chatr-omni-2.1-mlx-4bit"]["executable"] is False


def test_download_cancel_and_verify_fixture(tmp_path: Path) -> None:
    app = create_app(_settings(tmp_path), adapter=MockAdapter())
    with TestClient(app) as client:
        # Fixture download record for cancel lifecycle test.
        dl = app.state.repo.create_model_download(
            ModelDownloadJob(
                model_id="z-image-turbo-q6",
                repo="mflux-community/z-image-turbo-mflux-q6",
                revision="d7afd5957de989f71b51108a70cb764ad2c2166c",
                status=ModelDownloadStatus.DOWNLOADING,
                total_bytes=1024,
            )
        )
        cancelled = client.post(f"/models/downloads/{dl.id}/cancel", headers=HEADERS)
        assert cancelled.status_code == 200
        assert cancelled.json()["status"] == "cancelled"

        # Real local integrity verification test against already-cached qwen3-4b-4bit snapshot (0 bytes downloaded).
        res = client.post(
            "/models/download",
            headers=HEADERS,
            json={"model_id": "qwen3-4b-4bit"},
        )
        assert res.status_code == 202
        dl_id = res.json()["id"]
        final = None
        for _ in range(100):
            r = client.get(f"/models/downloads/{dl_id}", headers=HEADERS).json()
            if r["status"] in {"succeeded", "failed", "cancelled"}:
                final = r
                break
            time.sleep(0.1)
        assert final is not None
        assert final["status"] == "succeeded"
        assert final["checksum"] and len(final["checksum"]) == 64
