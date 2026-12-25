"""Hugging Face Hub discovery and compatibility classification (read-only, no auto-download)."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from studio.adapters.sdk import AdapterRegistry, CompatibilityStatus

HF_API_MODELS_URL = "https://huggingface.co/api/models"


def _infer_runtime_and_compatibility(
    repo_id: str,
    tags: list[str],
    registry: AdapterRegistry,
) -> tuple[str, str, str, CompatibilityStatus]:
    lower = repo_id.lower()
    tag_set = {t.lower() for t in tags}

    if "z-image-turbo" in lower and "mflux" in lower:
        return "mflux", "s3-dit-z-image-turbo", "q4" if "q4" in lower else "unknown", CompatibilityStatus.SUPPORTED
    if "flux2-klein-4b" in lower and "mflux" in lower:
        return "mflux", "flux2-klein-4b", "q4" if "q4" in lower else "unknown", CompatibilityStatus.SUPPORTED
    if "qwen3-4b" in lower and "4bit" in lower and "mlx" in lower:
        return "mlx-lm", "qwen3-4b-instruct", "q4", CompatibilityStatus.SUPPORTED
    if "qwen2.5-vl-7b" in lower and "4bit" in lower and "mlx" in lower:
        return "mlx-vlm", "qwen2.5-vl-7b", "q4", CompatibilityStatus.SUPPORTED
    if "seedvr2" in lower:
        return "mflux", "seedvr2-3b", "q4" if "q4" in lower else "unknown", CompatibilityStatus.EXPERIMENTAL
    if "chatr-omni" in lower or "qwen-image-2.1" in lower:
        return "mflux", "qwen-image-2.1-omni", "q4" if "4bit" in lower else "unknown", CompatibilityStatus.EXPERIMENTAL
    if "gguf" in tag_set or "gguf" in lower:
        return "llama.cpp", "gguf-unknown", "gguf", CompatibilityStatus.UNSUPPORTED
    if "mlx" in tag_set or "mlx" in lower:
        return "mlx", "mlx-unverified", "4bit" if "4bit" in lower else "unknown", CompatibilityStatus.UNVERIFIED
    # Never assume an arbitrary Hugging Face repository is executable.
    return "unknown", "unknown", "unknown", CompatibilityStatus.UNSUPPORTED


def parse_hf_model_entry(entry: dict[str, Any], registry: AdapterRegistry) -> dict[str, Any]:
    repo_id = str(entry.get("id") or entry.get("modelId") or "")
    tags = [str(t) for t in entry.get("tags") or []]
    license_tag = next((t.split(":", 1)[1] for t in tags if t.startswith("license:")), "unknown")
    runtime, arch, quant, compat = _infer_runtime_and_compatibility(repo_id, tags, registry)
    adapter = registry.find_for_architecture(arch)
    return {
        "repo": repo_id,
        "revision": str(entry.get("sha") or "unpinned"),
        "runtime": runtime,
        "architecture": arch,
        "quantization": quant,
        "license": license_tag,
        "downloads": entry.get("downloads"),
        "likes": entry.get("likes"),
        "compatibility_status": compat.value,
        "adapter_id": adapter.id if adapter else None,
        "executable": compat in {CompatibilityStatus.INSTALLED, CompatibilityStatus.SUPPORTED},
        "runtime_requirements": (
            f"{adapter.runtime} (SDK v{adapter.sdk_version})" if adapter else "No verified adapter installed"
        ),
    }


def search_huggingface_models(
    query: str,
    registry: AdapterRegistry,
    *,
    limit: int = 15,
    timeout_s: float = 8.0,
) -> list[dict[str, Any]]:
    q = query.strip()
    if not q:
        return []
    bounded = max(1, min(limit, 50))
    params = urllib.parse.urlencode({"search": q, "limit": bounded, "sort": "downloads", "direction": -1})
    url = f"{HF_API_MODELS_URL}?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "MyGent-CreatorStudio/0.1"})
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Hugging Face search unavailable: {exc}") from exc
    if not isinstance(payload, list):
        return []
    return [parse_hf_model_entry(item, registry) for item in payload if isinstance(item, dict)]
