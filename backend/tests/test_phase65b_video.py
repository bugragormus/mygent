"""Phase 6.5B tests: VideoStore persistence, rights propagation, 403 export block, and FFmpeg assembly."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

from fastapi.testclient import TestClient

from studio.adapters.mock import MockAdapter
from studio.api.app import create_app
from studio.config import Settings
from studio.domain.models import Asset, CommercialStatus, new_id
from studio.video.assembler import assemble_video_project, write_srt


def _minimal_png(w: int = 64, h: int = 64, rgb: tuple[int, int, int] = (30, 60, 120)) -> bytes:
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def test_turkish_srt_utf8_and_ffmpeg_720p_render(tmp_path: Path) -> None:
    srt = write_srt([{"start_s": 0.0, "end_s": 1.5, "text": "Çğıİöşü — Türkçe altyazı testi"}], tmp_path / "tr.srt")
    assert "Çğıİöşü" in srt.read_text(encoding="utf-8")

    img = tmp_path / "scene.png"
    img.write_bytes(_minimal_png())
    out = tmp_path / "out.mp4"
    meta = assemble_video_project(
        [{"image_path": str(img), "duration_s": 1.0, "motion": "zoom_in"}],
        out,
        aspect="9:16",
        quality="720p",
        fps=24,
        subtitles=[{"start_s": 0.0, "end_s": 0.9, "text": "Test Çğıİöşü"}],
    )
    assert meta["width"] == 720 and meta["height"] == 1280
    assert meta["video_codec"] == "h264"
    assert meta["has_subtitles"] is True
    assert out.stat().st_size > 1000


def test_video_project_render_inherits_restricted_rights_and_blocks_commercial_403(tmp_path: Path) -> None:
    cfg = Settings(
        data_dir=tmp_path / "data",
        cache_dir=tmp_path / "cache",
        session_token="phase65b-token",
        worker_mode="mock",
        agent_mode="manual",
        min_free_disk_gb=0.01,
    )
    app = create_app(cfg, adapter=MockAdapter(delay_s=0.01))
    headers = {"Authorization": "Bearer phase65b-token"}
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
                sha256="1" * 64,
                byte_size=fpath.stat().st_size,
                width=64,
                height=64,
                prompt="restricted scene",
                seed=7,
                model_id="chatr-omni-2.1-mlx-4bit",
                model_revision="2f02ad877d551717c1e203d62e386ccf58ea6c2e",
                commercial_status=CommercialStatus.RESTRICTED,
                approved=True,
            )
        )
        proj = client.post(
            "/video/projects",
            headers=headers,
            json={
                "name": "Restricted Video",
                "aspect": "9:16",
                "quality": "720p",
                "scenes": [{"asset_id": aid, "duration_s": 1.0, "motion": "static"}],
                "commercial_allowed": True,  # must be overridden by restricted source asset!
            },
        )
        assert proj.status_code == 201
        ren = client.post(f"/video/projects/{proj.json()['id']}/render", headers=headers)
        assert ren.status_code == 201
        assert ren.json()["commercial_allowed"] is False

        rid = ren.json()["id"]
        assert client.get(f"/video/renders/{rid}/export?mode=internal", headers=headers).status_code == 200
        assert client.get(f"/video/renders/{rid}/export?mode=commercial", headers=headers).status_code == 403
