"""MFLUX CLI subprocess adapter (shell=False, allowlist args, real cancellation)."""

from __future__ import annotations

import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Callable

from studio.adapters.base import AdapterCancelledError, AdapterError, GenerationResult
from studio.domain.models import GenerationRequest, ModelRecord


class MfluxAdapter:
    def __init__(self, executable: str | None = None, cache_limit_gb: int = 12) -> None:
        self._explicit_executable = executable
        self.cache_limit_gb = cache_limit_gb
        self._loaded_model_id: str | None = None

    def _resolve_bin(self) -> str:
        if self._explicit_executable:
            return self._explicit_executable
        found = shutil.which("mflux-generate-z-image-turbo")
        if found:
            return found
        fallback = Path.home() / ".local" / "bin" / "mflux-generate-z-image-turbo"
        if fallback.exists():
            return str(fallback)
        raise AdapterError(
            "RUNTIME_UNAVAILABLE",
            "mflux-generate-z-image-turbo executable not found.",
        )

    def probe(self) -> bool:
        try:
            self._resolve_bin()
            return True
        except AdapterError:
            return False

    def capabilities(self) -> set[str]:
        return {"text-to-image"}

    def load(self, model: ModelRecord) -> None:
        if "text-to-image" not in model.capabilities:
            raise AdapterError(
                "UNSUPPORTED_CAPABILITY",
                f"Model '{model.id}' does not support text-to-image.",
            )
        if not self.probe():
            raise AdapterError("RUNTIME_UNAVAILABLE", "MFLUX runtime is unavailable.")
        self._loaded_model_id = model.id

    def generate(
        self,
        model: ModelRecord,
        request: GenerationRequest,
        output_path: Path,
        *,
        progress_cb: Callable[[float | None], None] | None = None,
        cancel_event: threading.Event | None = None,
        timeout_s: int = 600,
    ) -> GenerationResult:
        if "text-to-image" not in model.capabilities:
            raise AdapterError(
                "UNSUPPORTED_CAPABILITY",
                f"Model '{model.id}' does not support text-to-image.",
            )
        exe = self._resolve_bin()
        output_path.parent.mkdir(parents=True, exist_ok=True)

        cmd = [
            exe,
            "--model",
            model.repo,
            "--base-model",
            "z-image-turbo",
            "--prompt",
            request.prompt,
            "--width",
            str(request.width),
            "--height",
            str(request.height),
            "--steps",
            str(request.steps),
            "--seed",
            str(request.seed),
            "--mlx-cache-limit-gb",
            str(self.cache_limit_gb),
            "--make-conf",
            "--output",
            str(output_path),
        ]
        if request.negative_prompt:
            cmd.extend(["--negative-prompt", request.negative_prompt])

        if progress_cb:
            progress_cb(None)  # indeterminate until step parsing is added

        proc = subprocess.Popen(
            cmd,
            shell=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        deadline = time.monotonic() + timeout_s
        try:
            while proc.poll() is None:
                if cancel_event and cancel_event.is_set():
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait(timeout=5)
                    if output_path.exists():
                        output_path.unlink(missing_ok=True)
                    raise AdapterCancelledError()
                if time.monotonic() > deadline:
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait(timeout=5)
                    raise AdapterError("TIMEOUT", f"Generation exceeded {timeout_s}s.")
                time.sleep(0.2)
            stdout, stderr = proc.communicate(timeout=5)
        except Exception:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
            raise

        if proc.returncode != 0:
            raise AdapterError(
                "WORKER_FAILED",
                f"mflux exited with code {proc.returncode}: {(stderr or stdout)[-600:]}",
            )
        if not output_path.exists() or output_path.stat().st_size == 0:
            raise AdapterError("EMPTY_OUTPUT", "Worker succeeded but output file is missing.")

        return GenerationResult(
            output_path=output_path,
            width=request.width,
            height=request.height,
            params={
                "steps": request.steps,
                "seed": request.seed,
                "width": request.width,
                "height": request.height,
                "quantization": model.quantization,
                "runtime": "mflux",
            },
        )

    def unload(self) -> None:
        self._loaded_model_id = None
