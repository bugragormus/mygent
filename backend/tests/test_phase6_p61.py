"""P6.1 — Runtime discovery, adapter capability reporting, and resource admission."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from studio.adapters.sdk import build_default_adapter_registry, discover_local_runtimes
from studio.api.app import create_app
from studio.config import Settings


def test_discover_local_runtimes_reports_structured_probes() -> None:
    probes = discover_local_runtimes()
    ids = {p.id for p in probes}
    assert {
        "mflux-z-image-turbo",
        "mflux-flux2-edit",
        "mflux-seedvr2",
        "mlx-lm",
        "mlx-vlm",
        "llama-cpp-mtmd",
        "ffmpeg",
        "espeak-ng",
    }.issubset(ids)
    for p in probes:
        assert p.default_timeout_s > 0
        assert p.supports_cancel is True
        if p.installed:
            assert p.path is not None


def test_hub_runtimes_endpoint_returns_live_metrics(tmp_path: Path) -> None:
    cfg = Settings(
        data_dir=tmp_path / "data",
        cache_dir=tmp_path / "cache",
        session_token="p61-tok",
        worker_mode="mock",
        agent_mode="manual",
        min_free_disk_gb=0.0,
    )
    app = create_app(cfg)
    with TestClient(app) as client:
        unauth = client.get("/hub/runtimes")
        assert unauth.status_code == 401
        r = client.get("/hub/runtimes", headers={"Authorization": "Bearer p61-tok"})
        assert r.status_code == 200
        body = r.json()
        assert body["free_disk_gb"] >= 0
        assert isinstance(body["runtimes"], list) and len(body["runtimes"]) >= 8


def test_adapter_registry_includes_enhancement_and_reward_descriptors() -> None:
    reg = build_default_adapter_registry()
    assert reg.find_for_architecture("seedvr2-3b") is not None
    assert reg.find_for_architecture("photoagent-ugc-reward-7b-gguf") is not None
    assert len(reg.find_for_capability("enhancement")) >= 1
    assert len(reg.find_for_capability("reward-scoring")) >= 1
