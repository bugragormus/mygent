"""Centralized, secure local asset import with magic-byte validation and provenance."""

from __future__ import annotations

import hashlib
import os
import shutil
import stat
import struct
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from studio.storage.assets import make_asset_relative_path, safe_resolve

MAX_IMAGE_BYTES = 50 * 1024 * 1024   # 50 MiB
MAX_AUDIO_BYTES = 200 * 1024 * 1024  # 200 MiB
MAX_VIDEO_BYTES = 500 * 1024 * 1024  # 500 MiB

MIME_BY_EXT: dict[str, str] = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".mp4": "video/mp4",
}


class AssetImportError(ValueError):
    def __init__(self, code: str, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True)
class DetectedMedia:
    media_type: str       # "image" | "audio" | "video"
    canonical_ext: str    # ".png" | ".jpg" | ".webp" | ".wav" | ".mp3" | ".mp4"
    mime_type: str
    width: int
    height: int
    max_bytes: int


def mime_for_path(path_or_rel: str) -> str:
    ext = Path(path_or_rel).suffix.lower()
    return MIME_BY_EXT.get(ext, "application/octet-stream")


def _png_dimensions(header: bytes) -> tuple[int, int]:
    if len(header) >= 24 and header[12:16] == b"IHDR":
        w, h = struct.unpack(">II", header[16:24])
        return max(0, int(w)), max(0, int(h))
    return 0, 0


def _jpeg_dimensions(path: Path) -> tuple[int, int]:
    """Parse JPEG SOF marker safely without external dependencies."""
    try:
        with path.open("rb") as f:
            data = f.read(2 * 1024 * 1024)
        if len(data) < 4 or data[:2] != b"\xff\xd8":
            return 0, 0
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            while i < len(data) and data[i] == 0xFF:
                i += 1
            if i >= len(data):
                break
            marker = data[i]
            i += 1
            if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
                continue
            if i + 2 > len(data):
                break
            seg_len = struct.unpack(">H", data[i : i + 2])[0]
            if seg_len < 2 or i + seg_len > len(data):
                break
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                if i + 7 <= len(data):
                    h, w = struct.unpack(">HH", data[i + 3 : i + 7])
                    return max(0, int(w)), max(0, int(h))
                break
            i += seg_len
    except Exception:
        pass
    return 0, 0


def _webp_dimensions(header: bytes) -> tuple[int, int]:
    try:
        if len(header) >= 30 and header[12:16] == b"VP8X":
            w = 1 + int.from_bytes(header[24:27], "little")
            h = 1 + int.from_bytes(header[27:30], "little")
            return max(0, w), max(0, h)
        if len(header) >= 30 and header[12:16] == b"VP8 ":
            w, h = struct.unpack("<HH", header[26:30])
            return w & 0x3FFF, h & 0x3FFF
        if len(header) >= 25 and header[12:16] == b"VP8L":
            b0, b1, b2, b3 = header[21], header[22], header[23], header[24]
            w = 1 + (((b1 & 0x3F) << 8) | b0)
            h = 1 + (((b3 & 0x0F) << 10) | (b2 << 2) | ((b1 & 0xC0) >> 6))
            return max(0, w), max(0, h)
    except Exception:
        pass
    return 0, 0


def detect_media_type(path: Path) -> DetectedMedia:
    """Validate actual file content using magic bytes (never trusts extension alone)."""
    with path.open("rb") as f:
        header = f.read(64)

    if len(header) < 4:
        raise AssetImportError("INVALID_FILE", "File is too small or corrupted.")

    # PNG
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        w, h = _png_dimensions(header)
        if w <= 0 or h <= 0:
            raise AssetImportError("INVALID_PNG", "PNG header is malformed or missing dimensions.")
        return DetectedMedia("image", ".png", "image/png", w, h, MAX_IMAGE_BYTES)

    # JPEG
    if header.startswith(b"\xff\xd8\xff"):
        w, h = _jpeg_dimensions(path)
        return DetectedMedia("image", ".jpg", "image/jpeg", w, h, MAX_IMAGE_BYTES)

    # WebP
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        w, h = _webp_dimensions(header)
        return DetectedMedia("image", ".webp", "image/webp", w, h, MAX_IMAGE_BYTES)

    # WAV
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WAVE":
        return DetectedMedia("audio", ".wav", "audio/wav", 0, 0, MAX_AUDIO_BYTES)

    # MP3 (ID3v2 tag or MPEG audio frame sync)
    if header[:3] == b"ID3" or (
        header[0] == 0xFF and (header[1] & 0xE0) == 0xE0 and (header[1] & 0x18) != 0x08
    ):
        return DetectedMedia("audio", ".mp3", "audio/mpeg", 0, 0, MAX_AUDIO_BYTES)

    # MP4 (ISO BMFF ftyp box)
    if len(header) >= 12 and header[4:8] == b"ftyp":
        return DetectedMedia("video", ".mp4", "video/mp4", 0, 0, MAX_VIDEO_BYTES)

    raise AssetImportError(
        "UNSUPPORTED_MEDIA_TYPE",
        "Unsupported or invalid file content. Supported: PNG, JPEG, WebP, WAV, MP3, MP4.",
        status_code=415,
    )


def validate_and_copy_import(
    source_path_str: str,
    *,
    assets_dir: Path,
    asset_id: str,
) -> tuple[DetectedMedia, str, str, int, str]:
    """Validate local source file and atomically copy into managed assets storage.

    Returns (media_info, relative_path, sha256_hex, byte_size, original_filename).
    """
    raw = (source_path_str or "").strip()
    if not raw:
        raise AssetImportError("MISSING_PATH", "file_path is required.")
    src = Path(raw).expanduser()
    if not src.is_absolute():
        raise AssetImportError("RELATIVE_PATH_NOT_ALLOWED", "file_path must be an absolute path.")
    if not src.exists():
        raise AssetImportError("FILE_NOT_FOUND", f"Source file does not exist: {src.name}", status_code=404)
    st = os.stat(src, follow_symlinks=True)
    if not stat.S_ISREG(st.st_mode):
        raise AssetImportError("NOT_A_REGULAR_FILE", "Source path must point to a regular file.")
    if st.st_size <= 0:
        raise AssetImportError("EMPTY_FILE", "Source file is empty.")

    media = detect_media_type(src)
    if st.st_size > media.max_bytes:
        raise AssetImportError(
            "FILE_TOO_LARGE",
            f"File exceeds maximum allowed size for {media.media_type} ({media.max_bytes // (1024 * 1024)} MiB).",
            status_code=413,
        )

    rel_path = make_asset_relative_path(asset_id, media.canonical_ext)
    dest = safe_resolve(assets_dir, rel_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".tmp")

    digest = hashlib.sha256()
    total = 0
    try:
        with src.open("rb") as rf, tmp.open("wb") as wf:
            while True:
                chunk = rf.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > media.max_bytes:
                    raise AssetImportError("FILE_TOO_LARGE", "File grew beyond maximum allowed size.", status_code=413)
                digest.update(chunk)
                wf.write(chunk)
        os.replace(tmp, dest)
    except Exception:
        if tmp.exists():
            tmp.unlink(missing_ok=True)
        raise

    return media, rel_path, digest.hexdigest(), total, src.name


def build_import_params(
    *,
    media: DetectedMedia,
    original_filename: str,
    notes: str = "",
) -> dict[str, Any]:
    return {
        "source_kind": "local_import",
        "media_type": media.media_type,
        "mime_type": media.mime_type,
        "original_filename": original_filename,
        "rights_status": "unverified_user_import",
        "notes": notes.strip(),
        "imported_at": datetime.now(timezone.utc).isoformat(),
    }
