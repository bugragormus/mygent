"""Adapter protocol and explicit capability errors."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Callable, Protocol

from pydantic import BaseModel

from studio.domain.models import GenerationRequest, ModelRecord


class AdapterError(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class AdapterCancelledError(AdapterError):
    def __init__(self, message: str = "Generation cancelled by user") -> None:
        super().__init__("CANCELLED", message)


class GenerationResult(BaseModel):
    output_path: Path
    width: int
    height: int
    params: dict


class ImageAdapter(Protocol):
    def probe(self) -> bool: ...
    def capabilities(self) -> set[str]: ...
    def load(self, model: ModelRecord) -> None: ...
    def generate(
        self,
        model: ModelRecord,
        request: GenerationRequest,
        output_path: Path,
        *,
        source_image_path: Path | None = None,
        reference_image_paths: list[Path] | None = None,
        lora_paths: list[Path] | None = None,
        lora_scales: list[float] | None = None,
        progress_cb: Callable[[float | None], None] | None = None,
        cancel_event: threading.Event | None = None,
        timeout_s: int = 600,
    ) -> GenerationResult: ...
    def unload(self) -> None: ...
