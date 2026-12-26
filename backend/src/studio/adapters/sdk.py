"""Versioned Model Adapter SDK (v1.0) and capability-based adapter discovery."""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from studio.domain.models import ModelRecord, ValidationStatus

ADAPTER_SDK_VERSION = "1.0"


@dataclass(frozen=True)
class RuntimeProbe:
    """Live dependency and capability probe for a local inference runtime."""

    id: str
    binary: str
    installed: bool
    path: str | None
    version: str | None
    capabilities: tuple[str, ...] = field(default_factory=tuple)
    supports_cancel: bool = True
    default_timeout_s: int = 300
    notes: str = ""

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "binary": self.binary,
            "installed": self.installed,
            "path": self.path,
            "version": self.version,
            "capabilities": list(self.capabilities),
            "supports_cancel": self.supports_cancel,
            "default_timeout_s": self.default_timeout_s,
            "notes": self.notes,
        }


def managed_home() -> Path:
    env_home = os.environ.get("MYGENT_HOME", "").strip()
    if env_home:
        return Path(env_home).expanduser()
    return Path.home() / "Library" / "Application Support" / "MyGent"


def managed_bin_dir() -> Path:
    return managed_home() / "bin"


def _find_binary(name: str) -> str | None:
    managed = managed_bin_dir() / name
    if managed.exists() and os.access(managed, os.X_OK):
        return str(managed)
    found = shutil.which(name)
    if found:
        return found
    local_bin = Path.home() / ".local" / "bin" / name
    if local_bin.exists() and os.access(local_bin, os.X_OK):
        return str(local_bin)
    return None


def _probe_version(binary_path: str | None, args: tuple[str, ...] = ("--version",)) -> str | None:
    if not binary_path:
        return None
    try:
        proc = subprocess.run(
            [binary_path, *args],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        out = (proc.stdout or proc.stderr or "").strip().splitlines()
        return out[0][:120] if out else None
    except Exception:
        return None


def discover_local_runtimes() -> list[RuntimeProbe]:
    """Probe installed local MLX, mflux, llama.cpp, enhancement, LoRA, and media runtimes."""
    specs = (
        ("mflux-z-image-turbo", "mflux-generate-z-image-turbo", ("text-to-image",), 240, "S3-DiT Z-Image Turbo CLI"),
        ("mflux-flux2-edit", "mflux-generate-flux2-edit", ("image-edit", "text-to-image"), 240, "FLUX.2 Klein edit CLI"),
        ("mflux-seedvr2", "mflux-upscale-seedvr2", ("upscale", "enhancement"), 360, "SeedVR2 upscaler CLI (model download required)"),
        ("mflux-lora", "mflux-lora-library", ("lora-inference",), 120, "mflux LoRA adapter inspection/library CLI"),
        ("mflux-train", "mflux-train", ("lora-training",), 1800, "mflux LoRA training CLI (approval required before training)"),
        ("mlx-lm", "mlx_lm.generate", ("planning", "prompt-revision", "text-generation"), 120, "Apple MLX language model CLI"),
        ("mlx-vlm", "mlx_vlm.generate", ("vision-review", "character-consistency"), 180, "Apple MLX vision-language CLI"),
        ("llama-cpp", "llama-cli", ("text-generation", "gguf"), 180, "llama.cpp GGUF CLI"),
        ("llama-cpp-mtmd", "llama-mtmd-cli", ("reward-scoring", "vision-review", "gguf"), 180, "llama.cpp multimodal CLI (PhotoAgent-UGC-Reward ready)"),
        ("ffmpeg", "ffmpeg", ("media-transcode", "video-assembly", "audio-processing"), 180, "FFmpeg local media pipeline"),
        ("espeak-ng", "espeak-ng", ("tts-basic",), 60, "eSpeak NG lightweight local TTS"),
    )
    probes: list[RuntimeProbe] = []
    for rid, binary, caps, timeout_s, notes in specs:
        path = _find_binary(binary)
        version = _probe_version(path, ("-version",) if binary == "ffmpeg" else ("--version",)) if path else None
        probes.append(
            RuntimeProbe(
                id=rid,
                binary=binary,
                installed=path is not None,
                path=path,
                version=version,
                capabilities=caps,
                supports_cancel=True,
                default_timeout_s=timeout_s,
                notes=notes,
            )
        )
    return probes


class CompatibilityStatus(str, Enum):
    INSTALLED = "installed"
    SUPPORTED = "supported"
    EXPERIMENTAL = "experimental"
    UNSUPPORTED = "unsupported"
    UNVERIFIED = "unverified"


@dataclass(frozen=True)
class AdapterDescriptor:
    id: str
    runtime: str
    sdk_version: str = ADAPTER_SDK_VERSION
    supported_architectures: tuple[str, ...] = field(default_factory=tuple)
    capabilities: tuple[str, ...] = field(default_factory=tuple)
    supports_cancel: bool = True
    supports_reference_images: bool = False
    installed: bool = True
    notes: str = ""

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "sdk_version": self.sdk_version,
            "runtime": self.runtime,
            "supported_architectures": list(self.supported_architectures),
            "capabilities": list(self.capabilities),
            "supports_cancel": self.supports_cancel,
            "supports_reference_images": self.supports_reference_images,
            "installed": self.installed,
            "notes": self.notes,
        }


class AdapterRegistry:
    """Capability- and architecture-based registry for Model Adapter SDK v1.0."""

    def __init__(self) -> None:
        self._descriptors: dict[str, AdapterDescriptor] = {}

    def register(self, descriptor: AdapterDescriptor) -> None:
        if descriptor.sdk_version != ADAPTER_SDK_VERSION:
            raise ValueError(
                f"Adapter '{descriptor.id}' targets SDK {descriptor.sdk_version}; "
                f"expected {ADAPTER_SDK_VERSION}"
            )
        self._descriptors[descriptor.id] = descriptor

    def list_descriptors(self) -> list[AdapterDescriptor]:
        return list(self._descriptors.values())

    def find_for_capability(self, capability: str) -> list[AdapterDescriptor]:
        return [d for d in self._descriptors.values() if capability in d.capabilities]

    def find_for_architecture(self, architecture: str) -> AdapterDescriptor | None:
        for d in self._descriptors.values():
            if architecture in d.supported_architectures:
                return d
        return None

    def classify_model(
        self,
        model: ModelRecord,
        *,
        is_locally_cached: bool,
    ) -> tuple[CompatibilityStatus, str | None]:
        """Classify a model strictly — never assumes arbitrary repos are executable."""
        adapter = self.find_for_architecture(model.architecture)
        if adapter is None:
            if model.validation_status == ValidationStatus.EXPERIMENTAL:
                return CompatibilityStatus.EXPERIMENTAL, None
            return CompatibilityStatus.UNSUPPORTED, None
        if not adapter.installed:
            return CompatibilityStatus.UNSUPPORTED, adapter.id
        if model.validation_status == ValidationStatus.EXPERIMENTAL:
            return CompatibilityStatus.EXPERIMENTAL, adapter.id
        if is_locally_cached and model.validation_status == ValidationStatus.VALIDATED:
            return CompatibilityStatus.INSTALLED, adapter.id
        if model.validation_status == ValidationStatus.VALIDATED:
            return CompatibilityStatus.SUPPORTED, adapter.id
        if is_locally_cached:
            return CompatibilityStatus.UNVERIFIED, adapter.id
        return CompatibilityStatus.SUPPORTED, adapter.id


def build_default_adapter_registry() -> AdapterRegistry:
    reg = AdapterRegistry()
    reg.register(
        AdapterDescriptor(
            id="mflux-z-image-turbo",
            runtime="mflux",
            supported_architectures=("s3-dit-z-image-turbo",),
            capabilities=("text-to-image",),
            supports_cancel=True,
            supports_reference_images=False,
            installed=True,
            notes="Verified on Apple M4 Pro 24 GB via mflux-generate-z-image-turbo.",
        )
    )
    reg.register(
        AdapterDescriptor(
            id="mflux-flux2-klein-4b",
            runtime="mflux",
            supported_architectures=("flux2-klein-4b",),
            capabilities=("text-to-image", "image-edit"),
            supports_cancel=True,
            supports_reference_images=True,
            installed=True,
            notes="Verified on Apple M4 Pro 24 GB via mflux-generate-flux2[-edit].",
        )
    )
    reg.register(
        AdapterDescriptor(
            id="mlx-lm-planner",
            runtime="mlx-lm",
            supported_architectures=("qwen3-4b-instruct", "qwen3-8b-instruct"),
            capabilities=("planning", "prompt-revision"),
            supports_cancel=True,
            supports_reference_images=False,
            installed=True,
            notes="Verified on Apple M4 Pro 24 GB via mlx_lm.generate.",
        )
    )
    reg.register(
        AdapterDescriptor(
            id="mlx-vlm-reviewer",
            runtime="mlx-vlm",
            supported_architectures=("qwen2.5-vl-7b",),
            capabilities=("vision-review", "character-consistency"),
            supports_cancel=True,
            supports_reference_images=True,
            installed=True,
            notes="Verified on Apple M4 Pro 24 GB via mlx_vlm.generate.",
        )
    )
    llama_mtmd_installed = _find_binary("llama-mtmd-cli") is not None
    reg.register(
        AdapterDescriptor(
            id="llama-cpp-reward",
            runtime="llama.cpp",
            supported_architectures=("photoagent-ugc-reward-7b-gguf", "qwen2.5-vl-reward-gguf"),
            capabilities=("reward-scoring",),
            supports_cancel=True,
            supports_reference_images=True,
            installed=llama_mtmd_installed,
            notes=(
                "llama-mtmd-cli detected locally; GGUF + mmproj download pending user approval."
                if llama_mtmd_installed
                else "Requires llama-mtmd-cli (not installed)."
            ),
        )
    )
    seedvr2_installed = _find_binary("mflux-upscale-seedvr2") is not None
    reg.register(
        AdapterDescriptor(
            id="mflux-seedvr2-upscale",
            runtime="mflux",
            supported_architectures=("seedvr2-3b",),
            capabilities=("upscale", "enhancement"),
            supports_cancel=True,
            supports_reference_images=True,
            installed=seedvr2_installed,
            notes=(
                "mflux-upscale-seedvr2 CLI detected locally; model weights pending user approval."
                if seedvr2_installed
                else "Requires mflux-upscale-seedvr2 CLI."
            ),
        )
    )
    from studio.adapters.audio import KokoroAdapter, ChatterboxMultilingualAdapter

    kokoro_ok, _ = KokoroAdapter().is_available()
    reg.register(
        AdapterDescriptor(
            id="mlx-audio-kokoro",
            runtime="mlx-audio",
            supported_architectures=("kokoro-82m",),
            capabilities=("text_to_speech", "preset_voice", "audio_generation"),
            supports_cancel=True,
            supports_reference_images=False,
            installed=kokoro_ok,
            notes="Kokoro-82M-bf16 (Apache-2.0, EN presets only; no native Turkish).",
        )
    )
    chatterbox_ok, _ = ChatterboxMultilingualAdapter().is_available()
    reg.register(
        AdapterDescriptor(
            id="mlx-audio-chatterbox",
            runtime="mlx-audio",
            supported_architectures=("chatterbox-mtl-v3", "chatterbox-multilingual-v3"),
            capabilities=("text_to_speech", "multilingual_tts", "voice_cloning", "voice_conditioning", "audio_generation"),
            supports_cancel=True,
            supports_reference_images=False,
            installed=chatterbox_ok,
            notes="Chatterbox Multilingual V3 (MIT, native Turkish + English + 21 languages + authorized voice cloning).",
        )
    )
    return reg
