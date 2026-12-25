"""Safe file-based asset storage with strict path traversal protection."""

from __future__ import annotations

import hashlib
from pathlib import Path


class PathSecurityError(ValueError):
    """Raised when a resolved path escapes the configured root directory."""


def safe_resolve(root: Path, relative_path: str) -> Path:
    if not relative_path or relative_path.startswith(("/", "\\")):
        raise PathSecurityError("Absolute paths are not allowed")
    root_resolved = root.resolve()
    candidate = (root_resolved / relative_path).resolve()
    try:
        candidate.relative_to(root_resolved)
    except ValueError as exc:
        raise PathSecurityError("Path traversal detected") from exc
    return candidate


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def make_asset_relative_path(asset_id: str, ext: str = ".png") -> str:
    clean_ext = ext if ext.startswith(".") else f".{ext}"
    if "/" in asset_id or "\\" in asset_id or ".." in asset_id:
        raise PathSecurityError("Invalid asset identifier")
    return f"{asset_id[:2]}/{asset_id}{clean_ext}"
