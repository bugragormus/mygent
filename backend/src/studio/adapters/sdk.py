"""Versioned Model Adapter SDK (v1.0) and capability-based adapter discovery."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from studio.domain.models import ModelRecord, ValidationStatus

ADAPTER_SDK_VERSION = "1.0"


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
            supported_architectures=("qwen3-4b-instruct",),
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
    reg.register(
        AdapterDescriptor(
            id="llama-cpp-reward",
            runtime="llama.cpp",
            supported_architectures=("photoagent-ugc-reward-7b-gguf",),
            capabilities=("reward-scoring",),
            supports_cancel=True,
            supports_reference_images=False,
            installed=False,
            notes="Requires llama-mtmd-cli (not installed). Deferred pending approval.",
        )
    )
    return reg
