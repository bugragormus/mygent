"""Deterministic mock adapter strictly for automated tests and offline dev."""

from __future__ import annotations

import struct
import threading
import time
import zlib
from pathlib import Path
from typing import Callable

from studio.adapters.base import AdapterCancelledError, GenerationResult
from studio.domain.models import GenerationRequest, ModelRecord


def _minimal_png(width: int = 16, height: int = 16, rgb: tuple[int, int, int] = (48, 96, 160)) -> bytes:
    """Create a tiny valid PNG without external imaging dependencies."""

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack("!I", len(data))
            + tag
            + data
            + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack("!IIBBBBB", width, height, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + bytes(rgb) * width for _ in range(height))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


class MockAdapter:
    def __init__(self, delay_s: float = 0.05) -> None:
        self.delay_s = delay_s
        self.calls: list[dict] = []

    def probe(self) -> bool:
        return True

    def capabilities(self) -> set[str]:
        return {"text-to-image"}

    def load(self, model: ModelRecord) -> None:
        return None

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
        timeout_s: int = 60,
    ) -> GenerationResult:
        self.calls.append(
            {
                "model_id": model.id,
                "prompt": request.prompt,
                "seed": request.seed,
                "reference_count": len(reference_image_paths or []),
                "lora_count": len(lora_paths or []),
                "lora_scales": list(lora_scales or []),
            }
        )
        steps = 4
        for i in range(1, steps + 1):
            if cancel_event and cancel_event.is_set():
                raise AdapterCancelledError()
            if progress_cb:
                progress_cb(i / steps)
            time.sleep(self.delay_s / steps)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        rgb = (request.seed % 200, (request.seed * 7) % 200, 140)
        output_path.write_bytes(_minimal_png(16, 16, rgb))
        return GenerationResult(
            output_path=output_path,
            width=request.width,
            height=request.height,
            params={
                "steps": request.steps,
                "seed": request.seed,
                "width": request.width,
                "height": request.height,
                "runtime": "mock-dev-only",
            },
        )

    def unload(self) -> None:
        return None
