"""M3 — Audio Model Adapter SDK wrappers for Kokoro-82M-bf16 and Chatterbox Multilingual V3."""

from __future__ import annotations

import json
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from studio.adapters.base import AdapterCancelledError

KOKORO_MODEL_ID = "kokoro-82m-bf16"
KOKORO_REPO = "mlx-community/Kokoro-82M-bf16"
KOKORO_REVISION = "a71e4d38b236d968966a2002c4c895dbd12b1c3c"
KOKORO_PRESETS = ("af_heart", "af_bella", "am_adam", "am_michael", "bf_emma", "bm_george")

CHATTERBOX_MODEL_ID = "chatterbox-mtl-v3"
CHATTERBOX_REPO = "ResembleAI/chatterbox"
CHATTERBOX_REVISION = "5bb1f6ee58e50c3b8d408bc82a6d3740c2db6e18"
CHATTERBOX_LANGUAGES = (
    "ar", "da", "de", "el", "en", "es", "fi", "fr", "he", "hi", "it",
    "ja", "ko", "ms", "nl", "no", "pl", "pt", "ru", "sv", "sw", "tr", "zh",
)


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[4]


def default_audio_python() -> Path:
    from studio.adapters.sdk import managed_home

    managed = managed_home() / "audio-env" / ".venv" / "bin" / "python"
    if managed.exists():
        return managed
    return _repo_root() / "audio-env" / ".venv" / "bin" / "python"


def default_audio_worker() -> Path:
    from studio.adapters.sdk import managed_home

    managed = managed_home() / "audio-env" / "worker.py"
    if managed.exists():
        return managed
    return _repo_root() / "audio-env" / "worker.py"


def default_kokoro_snapshot() -> Path:
    return Path.home() / ".cache" / "mygent" / "models" / KOKORO_MODEL_ID / KOKORO_REVISION


def default_chatterbox_snapshot() -> Path:
    return Path.home() / ".cache" / "mygent" / "models" / CHATTERBOX_MODEL_ID / CHATTERBOX_REVISION


@dataclass(frozen=True)
class AudioSynthesisResult:
    model_id: str
    model_revision: str
    output_path: Path
    sample_rate: int
    duration_s: float
    load_s: float
    inference_s: float
    rtf: float
    byte_size: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "model_id": self.model_id,
            "model_revision": self.model_revision,
            "output_path": str(self.output_path),
            "sample_rate": self.sample_rate,
            "duration_s": self.duration_s,
            "load_s": self.load_s,
            "inference_s": self.inference_s,
            "rtf": self.rtf,
            "byte_size": self.byte_size,
        }


def _run_audio_worker(
    cmd: list[str],
    *,
    output_path: Path,
    model_revision: str,
    cancel_event: threading.Event | None = None,
    timeout_s: float = 180.0,
) -> AudioSynthesisResult:
    deadline = time.monotonic() + timeout_s
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        while proc.poll() is None:
            if cancel_event and cancel_event.is_set():
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                output_path.unlink(missing_ok=True)
                raise AdapterCancelledError("Audio synthesis cancelled")
            if time.monotonic() > deadline:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                output_path.unlink(missing_ok=True)
                raise TimeoutError("Audio synthesis timed out")
            time.sleep(0.1)
        stdout, stderr = proc.communicate()
    finally:
        if proc.poll() is None:
            proc.kill()

    if proc.returncode != 0:
        raise RuntimeError(f"Audio worker failed ({proc.returncode}): {(stderr or stdout)[-500:]}")

    payload = None
    for line in (stdout or "").splitlines():
        if line.startswith("MYGENT_AUDIO_RESULT:"):
            payload = json.loads(line[len("MYGENT_AUDIO_RESULT:") :])
            break
    if not payload:
        raise RuntimeError(f"Audio worker returned no structured result: {(stdout or stderr)[-300:]}")

    return AudioSynthesisResult(
        model_id=payload["model_id"],
        model_revision=model_revision,
        output_path=Path(payload["output_path"]),
        sample_rate=int(payload["sample_rate"]),
        duration_s=float(payload["duration_s"]),
        load_s=float(payload["load_s"]),
        inference_s=float(payload["inference_s"]),
        rtf=float(payload["rtf"]),
        byte_size=int(payload["byte_size"]),
    )


class KokoroAdapter:
    """Fast local English TTS adapter using Kokoro-82M-bf16 in isolated audio-env."""

    def __init__(self, snapshot_dir: Path | None = None, timeout_s: float = 120.0) -> None:
        self.snapshot_dir = snapshot_dir or default_kokoro_snapshot()
        self.timeout_s = timeout_s

    def is_available(self) -> tuple[bool, str | None]:
        if not default_audio_python().exists():
            return False, "audio-env Python not found"
        if not default_audio_worker().exists():
            return False, "audio-env/worker.py not found"
        if not (self.snapshot_dir / "kokoro-v1_0.safetensors").exists():
            return False, "kokoro-v1_0.safetensors missing"
        return True, None

    def synthesize(
        self,
        text: str,
        output_path: Path,
        *,
        voice: str = "af_heart",
        speed: float = 1.0,
        lang_code: str = "a",
        cancel_event: threading.Event | None = None,
    ) -> AudioSynthesisResult:
        ok, reason = self.is_available()
        if not ok:
            raise RuntimeError(f"Kokoro unavailable: {reason}")
        if not text.strip():
            raise ValueError("Text cannot be empty")
        if voice not in KOKORO_PRESETS:
            raise ValueError(f"Unsupported Kokoro preset voice '{voice}'")
        if not (0.5 <= speed <= 2.0):
            raise ValueError(f"Speed {speed} outside [0.5, 2.0]")
        if lang_code not in {"a", "b", "en"}:
            raise ValueError(f"Kokoro does not support language '{lang_code}' (use Chatterbox for Turkish)")

        mapped_lang = "a" if lang_code == "en" else lang_code
        cmd = [
            str(default_audio_python()),
            str(default_audio_worker()),
            "--engine", "kokoro",
            "--snapshot-dir", str(self.snapshot_dir),
            "--text", text,
            "--output", str(output_path),
            "--voice", voice,
            "--lang-code", mapped_lang,
            "--speed", f"{speed:.2f}",
        ]
        return _run_audio_worker(cmd, output_path=output_path, model_revision=KOKORO_REVISION, cancel_event=cancel_event, timeout_s=self.timeout_s)


class ChatterboxMultilingualAdapter:
    """Expressive local Turkish/English/multilingual TTS & authorized voice-cloning adapter."""

    def __init__(self, snapshot_dir: Path | None = None, timeout_s: float = 240.0) -> None:
        self.snapshot_dir = snapshot_dir or default_chatterbox_snapshot()
        self.timeout_s = timeout_s

    def is_available(self) -> tuple[bool, str | None]:
        if not default_audio_python().exists():
            return False, "audio-env Python not found"
        if not (self.snapshot_dir / "t3_mtl23ls_v3.safetensors").exists():
            return False, "t3_mtl23ls_v3.safetensors missing"
        if not (self.snapshot_dir / "s3gen_v3.safetensors").exists():
            return False, "s3gen_v3.safetensors missing"
        return True, None

    def synthesize(
        self,
        text: str,
        output_path: Path,
        *,
        lang_code: str = "tr",
        exaggeration: float = 0.3,
        cfg_weight: float = 0.5,
        temperature: float = 0.8,
        ref_audio: Path | None = None,
        cancel_event: threading.Event | None = None,
    ) -> AudioSynthesisResult:
        ok, reason = self.is_available()
        if not ok:
            raise RuntimeError(f"Chatterbox unavailable: {reason}")
        if not text.strip():
            raise ValueError("Text cannot be empty")
        if lang_code not in CHATTERBOX_LANGUAGES:
            raise ValueError(f"Unsupported Chatterbox language '{lang_code}'")

        cmd = [
            str(default_audio_python()),
            str(default_audio_worker()),
            "--engine", "chatterbox",
            "--snapshot-dir", str(self.snapshot_dir),
            "--text", text,
            "--output", str(output_path),
            "--lang-code", lang_code,
            "--exaggeration", f"{exaggeration:.2f}",
            "--cfg-weight", f"{cfg_weight:.2f}",
            "--temperature", f"{temperature:.2f}",
        ]
        if ref_audio is not None:
            if not ref_audio.exists():
                raise FileNotFoundError(f"Reference audio missing: {ref_audio}")
            cmd.extend(["--ref-audio", str(ref_audio)])

        return _run_audio_worker(cmd, output_path=output_path, model_revision=CHATTERBOX_REVISION, cancel_event=cancel_event, timeout_s=self.timeout_s)
