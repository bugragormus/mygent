"""M3 — SeedVR2 3B local upscaling adapter via installed mflux-upscale-seedvr2."""

from __future__ import annotations

import struct
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any


def read_png_dimensions(path: Path) -> tuple[int, int]:
    """Read (width, height) from a PNG IHDR chunk using stdlib only."""
    with open(path, "rb") as f:
        header = f.read(24)
    if len(header) >= 24 and header[:8] == b"\x89PNG\r\n\x1a\n" and header[12:16] == b"IHDR":
        w, h = struct.unpack(">II", header[16:24])
        return int(w), int(h)
    return 0, 0

from studio.adapters.base import AdapterCancelledError
from studio.adapters.sdk import _find_binary

SEEDVR2_MODEL_ID = "seedvr2-3b"
SEEDVR2_REPO = "numz/SeedVR2_comfyUI"
SEEDVR2_REVISION = "09ced71023636e9bc8cdf9cdecfb2625d1e691e8"
MAX_SAFE_RESOLUTION = 2160
MIN_SAFE_RESOLUTION = 256


def default_seedvr2_snapshot_dir() -> Path:
    return (
        Path.home()
        / ".cache"
        / "mygent"
        / "models"
        / SEEDVR2_MODEL_ID
        / SEEDVR2_REVISION
    )


@dataclass(frozen=True)
class SeedVR2UpscaleResult:
    output_path: Path
    duration_ms: int
    model_id: str
    model_revision: str
    resolution: int
    softness: float
    seed: int
    quantize: int | None
    low_ram: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "output_path": str(self.output_path),
            "duration_ms": self.duration_ms,
            "model_id": self.model_id,
            "model_revision": self.model_revision,
            "resolution": self.resolution,
            "softness": self.softness,
            "seed": self.seed,
            "quantize": self.quantize,
            "low_ram": self.low_ram,
        }


class SeedVR2Adapter:
    """Memory-safe, cancellable wrapper around mflux-upscale-seedvr2."""

    def __init__(self, snapshot_dir: Path | None = None, timeout_s: float = 420.0) -> None:
        self.snapshot_dir = snapshot_dir or default_seedvr2_snapshot_dir()
        self.timeout_s = timeout_s

    @property
    def transformer_path(self) -> Path:
        return self.snapshot_dir / "seedvr2_ema_3b_fp16.safetensors"

    @property
    def vae_path(self) -> Path:
        return self.snapshot_dir / "ema_vae_fp16.safetensors"

    def is_available(self) -> tuple[bool, str | None]:
        cli = _find_binary("mflux-upscale-seedvr2")
        if not cli:
            return False, "mflux-upscale-seedvr2 not installed"
        if not self.transformer_path.exists():
            return False, f"Transformer file missing: {self.transformer_path.name}"
        if not self.vae_path.exists():
            return False, f"VAE file missing: {self.vae_path.name}"
        return True, None

    def upscale_image(
        self,
        image_path: Path,
        output_path: Path,
        *,
        resolution: int = 1024,
        softness: float = 0.0,
        seed: int = 42,
        quantize: int | None = 4,
        low_ram: bool = True,
        mlx_cache_limit_gb: int = 8,
        vae_tiling: bool = True,
        cancel_event: threading.Event | None = None,
        timeout_s: float | None = None,
    ) -> SeedVR2UpscaleResult:
        ok, reason = self.is_available()
        if not ok:
            raise RuntimeError(f"SeedVR2 unavailable: {reason}")
        if not image_path.exists():
            raise FileNotFoundError(f"Input image not found: {image_path}")
        if resolution < MIN_SAFE_RESOLUTION or resolution > MAX_SAFE_RESOLUTION:
            raise ValueError(
                f"Resolution {resolution} outside safe bounds "
                f"[{MIN_SAFE_RESOLUTION}, {MAX_SAFE_RESOLUTION}]"
            )
        if softness < 0.0 or softness > 1.0:
            raise ValueError(f"Softness {softness} outside [0.0, 1.0]")

        cli = _find_binary("mflux-upscale-seedvr2")
        assert cli is not None
        output_path.parent.mkdir(parents=True, exist_ok=True)

        cmd = [
            cli,
            "--model",
            str(self.snapshot_dir),
            "--base-model",
            "seedvr2-3b",
            "--image-path",
            str(image_path),
            "--resolution",
            str(int(resolution)),
            "--softness",
            f"{softness:.2f}",
            "--seed",
            str(int(seed)),
            "--mlx-cache-limit-gb",
            str(max(4, min(int(mlx_cache_limit_gb), 16))),
            "--no-exif",
            "--output",
            str(output_path),
        ]
        if quantize is not None:
            cmd.extend(["--quantize", str(int(quantize))])
        if low_ram:
            cmd.append("--low-ram")
        if vae_tiling:
            cmd.append("--vae-tiling")

        t0 = time.perf_counter()
        deadline = time.monotonic() + (timeout_s if timeout_s is not None else self.timeout_s)
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            while proc.poll() is None:
                if cancel_event and cancel_event.is_set():
                    proc.terminate()
                    try:
                        proc.wait(timeout=4)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                    if output_path.exists():
                        output_path.unlink(missing_ok=True)
                    raise AdapterCancelledError("SeedVR2 upscale cancelled")
                if time.monotonic() > deadline:
                    proc.terminate()
                    try:
                        proc.wait(timeout=4)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                    if output_path.exists():
                        output_path.unlink(missing_ok=True)
                    raise TimeoutError("SeedVR2 upscale timed out")
                time.sleep(0.15)
            stdout, stderr = proc.communicate()
        finally:
            if proc.poll() is None:
                proc.kill()

        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        if proc.returncode != 0 or not output_path.exists():
            raise RuntimeError(
                f"mflux-upscale-seedvr2 failed ({proc.returncode}): {(stderr or stdout)[-500:]}"
            )

        return SeedVR2UpscaleResult(
            output_path=output_path,
            duration_ms=elapsed_ms,
            model_id=SEEDVR2_MODEL_ID,
            model_revision=SEEDVR2_REVISION,
            resolution=int(resolution),
            softness=float(softness),
            seed=int(seed),
            quantize=quantize,
            low_ram=low_ram,
        )
