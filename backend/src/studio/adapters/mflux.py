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

    def _resolve_bin(self, name: str = "mflux-generate-z-image-turbo") -> str:
        if self._explicit_executable and name == "mflux-generate-z-image-turbo":
            return self._explicit_executable
        found = shutil.which(name)
        if found:
            return found
        fallback = Path.home() / ".local" / "bin" / name
        if fallback.exists():
            return str(fallback)
        raise AdapterError(
            "RUNTIME_UNAVAILABLE",
            f"{name} executable not found.",
        )

    def probe(self) -> bool:
        try:
            self._resolve_bin()
            return True
        except AdapterError:
            return False

    def capabilities(self) -> set[str]:
        return {"text-to-image", "image-edit"}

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
        source_image_path: Path | None = None,
        progress_cb: Callable[[float | None], None] | None = None,
        cancel_event: threading.Event | None = None,
        timeout_s: int = 600,
    ) -> GenerationResult:
        is_edit = source_image_path is not None
        required_cap = "image-edit" if is_edit else "text-to-image"
        if required_cap not in model.capabilities:
            raise AdapterError(
                "UNSUPPORTED_CAPABILITY",
                f"Model '{model.id}' does not support {required_cap}.",
            )
        exe_name = (
            "mflux-generate-flux2-edit"
            if is_edit
            else "mflux-generate-z-image-turbo"
        )
        base_model = "flux2-klein-4b" if is_edit else "z-image-turbo"
        exe = self._resolve_bin(exe_name)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        cmd = [
            exe,
            "--model",
            model.repo,
            "--base-model",
            base_model,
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
        if is_edit and source_image_path is not None:
            cmd.extend(["--image-paths", str(source_image_path)])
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
