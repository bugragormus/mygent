"""MFLUX CLI subprocess adapter with strict architecture routing and cancellation."""

from __future__ import annotations

import re
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Callable

from studio.adapters.base import AdapterCancelledError, AdapterError, GenerationResult
from studio.adapters.routing import get_route, resolve_model_ref
from studio.domain.models import GenerationRequest, ModelRecord


def _terminate_process(proc: subprocess.Popen[str]) -> None:
    if proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)


def _parse_peak_mlx_mb(text: str) -> float | None:
    match = re.search(r"Peak MLX memory:\s*([0-9.]+)\s*GB", text)
    if match:
        return round(float(match.group(1)) * 1024.0, 1)
    return None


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

    def load(self, model: ModelRecord, *, required_capability: str | None = None) -> None:
        route = get_route(model.architecture)
        if route is None:
            raise AdapterError(
                "UNSUPPORTED_ARCHITECTURE",
                f"Architecture '{model.architecture}' for model '{model.id}' is not supported or verified.",
            )
        if required_capability and required_capability not in model.capabilities:
            raise AdapterError(
                "UNSUPPORTED_CAPABILITY",
                f"Model '{model.id}' does not support {required_capability}.",
            )
        exe_name = (
            route.edit_executable
            if required_capability == "image-edit"
            else route.t2i_executable
        )
        if not exe_name:
            raise AdapterError(
                "UNSUPPORTED_CAPABILITY",
                f"Model architecture '{model.architecture}' does not support {required_capability}.",
            )
        self._resolve_bin(exe_name)
        self._loaded_model_id = model.id

    def build_command(
        self,
        model: ModelRecord,
        request: GenerationRequest,
        output_path: Path,
        *,
        source_image_path: Path | None = None,
        reference_image_paths: list[Path] | None = None,
        lora_paths: list[Path] | None = None,
        lora_scales: list[float] | None = None,
        resolve_executable: bool = True,
    ) -> tuple[list[str], bool]:
        """Build an exact allowlisted CLI command for the model's architecture.

        Returns (command_list, used_pinned_local_snapshot).
        """
        edit_paths: list[Path] = []
        if source_image_path is not None:
            edit_paths.append(source_image_path)
        if reference_image_paths:
            for rp in reference_image_paths:
                if rp not in edit_paths:
                    edit_paths.append(rp)
        is_edit = bool(edit_paths)
        required_cap = "image-edit" if is_edit else "text-to-image"
        route = get_route(model.architecture)
        if route is None:
            raise AdapterError(
                "UNSUPPORTED_ARCHITECTURE",
                f"Architecture '{model.architecture}' for model '{model.id}' is not supported or verified.",
            )
        if required_cap not in model.capabilities:
            raise AdapterError(
                "UNSUPPORTED_CAPABILITY",
                f"Model '{model.id}' does not support {required_cap}.",
            )
        exe_name = route.edit_executable if is_edit else route.t2i_executable
        if not exe_name:
            raise AdapterError(
                "UNSUPPORTED_CAPABILITY",
                f"Model architecture '{model.architecture}' does not support {required_cap}.",
            )
        if request.width > route.max_width or request.height > route.max_height:
            raise AdapterError(
                "CONSTRAINT_EXCEEDED",
                f"Requested size {request.width}x{request.height} exceeds safe limit "
                f"{route.max_width}x{route.max_height} for '{model.id}'.",
            )
        if request.steps > route.max_steps:
            raise AdapterError(
                "CONSTRAINT_EXCEEDED",
                f"Requested steps={request.steps} exceeds safe limit {route.max_steps} for '{model.id}'.",
            )

        exe = self._resolve_bin(exe_name) if resolve_executable else exe_name
        model_ref, is_pinned_local = resolve_model_ref(model)

        cmd = [
            exe,
            "--model",
            model_ref,
            "--base-model",
            route.base_model,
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
        if is_edit and edit_paths:
            cmd.extend(["--image-paths", *[str(p) for p in edit_paths]])
        if lora_paths:
            cmd.extend(["--lora-paths", *[str(p) for p in lora_paths]])
            if lora_scales:
                cmd.extend(["--lora-scales", *[f"{float(s):.2f}" for s in lora_scales]])
        return cmd, is_pinned_local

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
    ) -> GenerationResult:
        cmd, is_pinned_local = self.build_command(
            model,
            request,
            output_path,
            source_image_path=source_image_path,
            reference_image_paths=reference_image_paths,
            lora_paths=lora_paths,
            lora_scales=lora_scales,
            resolve_executable=True,
        )
        output_path.parent.mkdir(parents=True, exist_ok=True)
        if progress_cb:
            progress_cb(None)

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
                    _terminate_process(proc)
                    output_path.unlink(missing_ok=True)
                    raise AdapterCancelledError()
                if time.monotonic() > deadline:
                    _terminate_process(proc)
                    raise AdapterError("TIMEOUT", f"Generation exceeded {timeout_s}s.")
                time.sleep(0.2)
            stdout, stderr = proc.communicate(timeout=5)
        except Exception:
            _terminate_process(proc)
            raise

        if proc.returncode != 0:
            raise AdapterError(
                "WORKER_FAILED",
                f"mflux exited with code {proc.returncode}: {(stderr or stdout)[-600:]}",
            )
        if not output_path.exists() or output_path.stat().st_size == 0:
            raise AdapterError("EMPTY_OUTPUT", "Worker succeeded but output file is missing.")

        peak_mlx_mb = _parse_peak_mlx_mb((stdout or "") + "\n" + (stderr or ""))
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
                "architecture": model.architecture,
                "pinned_local": is_pinned_local,
                "peak_mlx_memory_mb": peak_mlx_mb,
            },
        )

    def unload(self) -> None:
        self._loaded_model_id = None
