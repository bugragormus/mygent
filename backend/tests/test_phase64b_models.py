"""Phase 6.4B tests: Qwen3-8B-4bit & ChatR Omni 2.1 registration, routing, and 403 export block."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

from fastapi.testclient import TestClient

from studio.adapters.mflux import MfluxAdapter
from studio.adapters.mock import MockAdapter
from studio.api.app import create_app
from studio.config import Settings
from studio.domain.models import Asset, CommercialStatus, GenerationRequest, new_id
from studio.storage.repository import default_model_registry


def _minimal_png() -> bytes:
    w = h = 16
    raw = b"".join(b"\x00" + bytes((40, 80, 120)) * w for _ in range(h))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def test_qwen3_8b_and_chatr_omni_registry_and_routing(tmp_path: Path) -> None:
    models = {m.id: m for m in default_model_registry()}

    q8 = models["qwen3-8b-4bit"]
    assert q8.revision == "545dc4251c05440727734bcd94334791f6ab0192"
    assert q8.commercial_status == CommercialStatus.ALLOWED
    assert q8.license == "Apache-2.0"

    chatr = models["chatr-omni-2.1-mlx-4bit"]
    assert chatr.revision == "2f02ad877d551717c1e203d62e386ccf58ea6c2e"
    assert chatr.commercial_status == CommercialStatus.RESTRICTED
    assert chatr.license == "qwen-research"

    adapter = MfluxAdapter(cache_limit_gb=8)
    req = GenerationRequest(model_id=chatr.id, prompt="studio ceramic mug", width=512, height=512, steps=8, seed=42)
    t2i_cmd, _ = adapter.build_command(chatr, req, tmp_path / "out.png", resolve_executable=False)
    assert t2i_cmd[0] == "mflux-generate-qwen-2.1"

    src = tmp_path / "src.png"
    src.write_bytes(_minimal_png())
    edit_cmd, _ = adapter.build_command(chatr, req, tmp_path / "edit.png", source_image_path=src, resolve_executable=False)
    assert edit_cmd[0] == "mflux-generate-qwen-2.1-edit"


def test_chatr_omni_asset_blocked_from_commercial_export_403(tmp_path: Path) -> None:
    cfg = Settings(
        data_dir=tmp_path / "data",
        cache_dir=tmp_path / "cache",
        session_token="phase64b-token",
        worker_mode="mock",
        agent_mode="manual",
        min_free_disk_gb=0.01,
    )
    app = create_app(cfg, adapter=MockAdapter(delay_s=0.01))
    headers = {"Authorization": "Bearer phase64b-token"}
    with TestClient(app) as client:
        aid = new_id()
        rel = f"test/{aid}.png"
        fpath = cfg.assets_dir / rel
        fpath.parent.mkdir(parents=True, exist_ok=True)
        fpath.write_bytes(_minimal_png())
        app.state.repo.create_asset(
            Asset(
                id=aid,
                relative_path=rel,
                sha256="0" * 64,
                byte_size=fpath.stat().st_size,
                width=16,
                height=16,
                prompt="studio ceramic mug",
                seed=42,
                model_id="chatr-omni-2.1-mlx-4bit",
                model_revision="2f02ad877d551717c1e203d62e386ccf58ea6c2e",
                commercial_status=CommercialStatus.RESTRICTED,
                approved=True,
            )
        )
        # Commercial export MUST return 403 even when approved=True!
        exp = client.get(f"/assets/{aid}/export?mode=commercial", headers=headers)
        assert exp.status_code == 403
