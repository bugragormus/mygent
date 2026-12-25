"""Explicit architecture-specific routing, constraints, and pinned snapshot resolution."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from studio.domain.models import ModelRecord


@dataclass(frozen=True)
class ArchitectureRoute:
    architecture: str
    t2i_executable: str | None
    edit_executable: str | None
    base_model: str
    max_width: int
    max_height: int
    max_steps: int
    default_steps: int
    estimated_peak_memory_mb: float


# Only architectures verified against installed CLI entrypoints are allowed.
ARCHITECTURE_ROUTES: dict[str, ArchitectureRoute] = {
    "s3-dit-z-image-turbo": ArchitectureRoute(
        architecture="s3-dit-z-image-turbo",
        t2i_executable="mflux-generate-z-image-turbo",
        edit_executable=None,
        base_model="z-image-turbo",
        max_width=1024,
        max_height=1024,
        max_steps=16,
        default_steps=9,
        estimated_peak_memory_mb=4096.0,
    ),
    "flux2-klein-4b": ArchitectureRoute(
        architecture="flux2-klein-4b",
        t2i_executable="mflux-generate-flux2",
        edit_executable="mflux-generate-flux2-edit",
        base_model="flux2-klein-4b",
        max_width=1024,
        max_height=1024,
        max_steps=12,
        default_steps=4,
        estimated_peak_memory_mb=6144.0,
    ),
    "qwen-image-2.1-omni": ArchitectureRoute(
        architecture="qwen-image-2.1-omni",
        t2i_executable="mflux-generate-qwen-2.1",
        edit_executable="mflux-generate-qwen-2.1-edit",
        base_model="qwen-image-2.1",
        max_width=1024,
        max_height=1024,
        max_steps=20,
        default_steps=8,
        estimated_peak_memory_mb=10240.0,
    ),
}


def get_route(architecture: str) -> ArchitectureRoute | None:
    return ARCHITECTURE_ROUTES.get(architecture)


def hf_hub_cache_dir() -> Path:
    return Path.home() / ".cache" / "huggingface" / "hub"


def resolve_cached_snapshot(repo: str, revision: str, cache_root: Path | None = None) -> Path | None:
    """Return the exact pinned Hugging Face snapshot directory if present locally."""
    if not revision or revision == "unpinned" or "/" not in repo:
        return None
    if ".." in repo or ".." in revision or "/" in revision:
        return None
    root = cache_root or hf_hub_cache_dir()
    repo_dir = f"models--{repo.replace('/', '--')}"
    snap = root / repo_dir / "snapshots" / revision
    if snap.is_dir() and any(snap.iterdir()):
        return snap
    return None


def resolve_model_ref(model: ModelRecord, cache_root: Path | None = None) -> tuple[str, bool]:
    """Return (path_or_repo, is_pinned_local). Never returns an unverified override path."""
    if model.local_path:
        lp = Path(model.local_path)
        if lp.is_dir() and any(lp.iterdir()):
            return str(lp), True
    cached = resolve_cached_snapshot(model.repo, model.revision, cache_root=cache_root)
    if cached is not None:
        return str(cached), True
    return model.repo, False
