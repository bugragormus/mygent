"""Tests for centralized secure local asset import (POST /assets/import)."""

from __future__ import annotations

import struct
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from studio.adapters.mock import MockAdapter
from studio.api.app import create_app
from studio.config import Settings

REPO_ROOT = Path(__file__).resolve().parents[2]
TOKEN = "test-import-token-123456"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


def _make_client(tmp_path: Path) -> TestClient:
    cfg = Settings(
        data_dir=tmp_path / "data",
        cache_dir=tmp_path / "cache",
        session_token=TOKEN,
        worker_mode="mock",
    )
    app = create_app(cfg, adapter=MockAdapter())
    return TestClient(app)


def _write_minimal_webp(path: Path, width: int = 32, height: int = 24) -> None:
    # Minimal RIFF/WEBP with VP8X chunk carrying canvas dimensions
    w_m1 = (width - 1).to_bytes(3, "little")
    h_m1 = (height - 1).to_bytes(3, "little")
    vp8x_payload = b"\x00\x00\x00\x00" + w_m1 + h_m1
    vp8x_chunk = b"VP8X" + struct.pack("<I", len(vp8x_payload)) + vp8x_payload
    riff_size = 4 + len(vp8x_chunk)
    path.write_bytes(b"RIFF" + struct.pack("<I", riff_size) + b"WEBP" + vp8x_chunk)


def _write_minimal_png(path: Path, width: int = 16, height: int = 16) -> None:
    import zlib
    def _chunk(t: bytes, d: bytes) -> bytes:
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    raw = (b"\x00" + b"\x80\x80\x80" * width) * height
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(raw)) + _chunk(b"IEND", b""))


def _write_minimal_wav(path: Path, duration_s: float = 0.25, sr: int = 16000) -> None:
    import wave
    n = int(sr * duration_s)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(b"\x00\x00" * n)


def _write_ffmpeg_media(tmp_path: Path) -> tuple[Path, Path, Path]:
    import subprocess
    from studio.adapters.sdk import _find_binary
    ff = _find_binary("ffmpeg") or "ffmpeg"
    jpg = tmp_path / "sample.jpg"
    mp3 = tmp_path / "sample.mp3"
    mp4 = tmp_path / "sample.mp4"
    wav = tmp_path / "src.wav"
    _write_minimal_wav(wav, 0.3)
    subprocess.run([ff, "-y", "-f", "lavfi", "-i", "color=c=gray:s=32x32:d=0.1", "-frames:v", "1", str(jpg)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    # Minimal valid ID3v2.3-tagged MP3 frame (avoids GPL libmp3lame dependency in LGPL FFmpeg)
    mp3.write_bytes(b"ID3\x03\x00\x00\x00\x00\x00\x00" + b"\xff\xfb\x90\x00" + b"\x00" * 413)
    subprocess.run([ff, "-y", "-f", "lavfi", "-i", "color=c=gray:s=32x32:d=0.2", "-c:v", "h264_videotoolbox", "-pix_fmt", "yuv420p", str(mp4)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return jpg, mp3, mp4


def test_import_supported_media_types_and_rights(tmp_path: Path) -> None:
    client = _make_client(tmp_path)

    webp_path = tmp_path / "sample.webp"
    _write_minimal_webp(webp_path, 48, 32)
    png_path = tmp_path / "sample.png"
    _write_minimal_png(png_path, 32, 32)
    wav_path = tmp_path / "sample.wav"
    _write_minimal_wav(wav_path, 0.25)
    jpg_path, mp3_path, mp4_path = _write_ffmpeg_media(tmp_path)

    cases = [
        (png_path, "image", "image/png"),
        (jpg_path, "image", "image/jpeg"),
        (webp_path, "image", "image/webp"),
        (wav_path, "audio", "audio/wav"),
        (mp3_path, "audio", "audio/mpeg"),
        (mp4_path, "video", "video/mp4"),
    ]

    seen_ids: set[str] = set()
    for src, expected_type, expected_mime in cases:
        assert src.exists(), f"Missing fixture: {src}"
        resp = client.post("/assets/import", json={"file_path": str(src)}, headers=AUTH)
        assert resp.status_code == 201, (src, resp.text)
        data = resp.json()
        asset = data["asset"]
        assert data["media_type"] == expected_type
        assert data["mime_type"] == expected_mime
        assert asset["id"] not in seen_ids
        seen_ids.add(asset["id"])

        # Rights and provenance restrictions enforced
        assert asset["commercial_status"] == "restricted"
        assert asset["approved"] is False
        assert asset["synthetic_label"] is False
        assert asset["model_id"] == "local-import"
        assert asset["params"]["source_kind"] == "local_import"
        assert asset["params"]["rights_status"] == "unverified_user_import"
        assert asset["byte_size"] == src.stat().st_size

        # File preview serves actual MIME type
        fresp = client.get(f"/assets/{asset['id']}/file", headers=AUTH)
        assert fresp.status_code == 200
        assert fresp.headers["content-type"].startswith(expected_mime)
        assert fresp.headers["x-commercial-status"] == "restricted"

        # Commercial export blocked; internal export allowed
        creq = client.get(f"/assets/{asset['id']}/export?mode=commercial", headers=AUTH)
        assert creq.status_code == 403
        ireq = client.get(f"/assets/{asset['id']}/export?mode=internal", headers=AUTH)
        assert ireq.status_code == 200


def test_import_rejects_invalid_and_spoofed_files(tmp_path: Path) -> None:
    client = _make_client(tmp_path)

    fake_png = tmp_path / "evil.png"
    fake_png.write_text("not really a png file")
    r = client.post("/assets/import", json={"file_path": str(fake_png)}, headers=AUTH)
    assert r.status_code == 415

    empty = tmp_path / "empty.png"
    empty.write_bytes(b"")
    r = client.post("/assets/import", json={"file_path": str(empty)}, headers=AUTH)
    assert r.status_code == 400

    r = client.post("/assets/import", json={"file_path": str(tmp_path / "missing.png")}, headers=AUTH)
    assert r.status_code == 404

    r = client.post("/assets/import", json={"file_path": str(tmp_path)}, headers=AUTH)
    assert r.status_code == 400

    r = client.post("/assets/import", json={"file_path": "relative/path.png"}, headers=AUTH)
    assert r.status_code == 400


def test_import_character_reference_project_and_restart_persistence(tmp_path: Path) -> None:
    client1 = _make_client(tmp_path)
    proj = client1.post("/projects", json={"name": "Import Test Project"}, headers=AUTH).json()
    char = client1.post(
        "/characters",
        json={"name": "Mila Test", "appearance": "auburn bob", "style": "editorial"},
        headers=AUTH,
    ).json()

    ref1 = tmp_path / "ref_01.png"
    ref2 = tmp_path / "ref_02.png"
    _write_minimal_png(ref1, 32, 32)
    _write_minimal_png(ref2, 32, 32)

    r1 = client1.post(
        "/assets/import",
        json={
            "file_path": str(ref1),
            "project_id": proj["id"],
            "character_id": char["id"],
            "attach_as_reference": True,
        },
        headers=AUTH,
    )
    assert r1.status_code == 201, r1.text
    a1 = r1.json()["asset"]
    assert a1["project_id"] == proj["id"]
    assert a1["id"] in r1.json()["character"]["reference_asset_ids"]

    r2 = client1.post(
        "/assets/import",
        json={
            "file_path": str(ref2),
            "project_id": proj["id"],
            "character_id": char["id"],
            "attach_as_reference": True,
        },
        headers=AUTH,
    )
    assert r2.status_code == 201, r2.text
    a2 = r2.json()["asset"]
    assert len(r2.json()["character"]["reference_asset_ids"]) == 2

    # Non-image cannot be attached as character reference
    wav = tmp_path / "bad_ref.wav"
    _write_minimal_wav(wav, 0.2)
    bad_ref = client1.post(
        "/assets/import",
        json={
            "file_path": str(wav),
            "character_id": char["id"],
            "attach_as_reference": True,
        },
        headers=AUTH,
    )
    assert bad_ref.status_code == 400

    # Duplicate import yields a unique asset ID
    dup = client1.post("/assets/import", json={"file_path": str(ref1)}, headers=AUTH)
    assert dup.status_code == 201
    assert dup.json()["asset"]["id"] != a1["id"]

    # Simulate restart by constructing a brand-new app instance on same data_dir
    client2 = _make_client(tmp_path)
    got_char = client2.get(f"/characters/{char['id']}", headers=AUTH).json()
    assert a1["id"] in got_char["reference_asset_ids"]
    assert a2["id"] in got_char["reference_asset_ids"]
    got_asset = client2.get(f"/assets/{a1['id']}", headers=AUTH).json()
    assert got_asset["commercial_status"] == "restricted"
    assert got_asset["project_id"] == proj["id"]
