"""M2 — PhotoAgent-UGC-Reward-7B-GGUF adapter via local llama-mtmd-cli.

PhotoAgent is an aesthetic reward model (1-5 integer rating inside <answer>...</answer>),
NOT a general-purpose visual reviewer. It complements Qwen2.5-VL without replacing it.
"""

from __future__ import annotations

import re
import subprocess
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from studio.adapters.base import AdapterCancelledError
from studio.adapters.sdk import _find_binary

PHOTOAGENT_MODEL_ID = "photoagent-ugc-reward-7b-gguf"
PHOTOAGENT_REPO = "prithivMLmods/PhotoAgent-UGC-Reward-7B-GGUF"
PHOTOAGENT_REVISION = "d62a7a64fd3b50e3f21c05d04d3bb9f68db44180"
PHOTOAGENT_QUANTIZATION = "Q4_K_M + mmproj-q8_0"
PHOTOAGENT_PROMPT_TEMPLATE_VERSION = "v1.0-aesthetic-1to5"

PHOTOAGENT_DEFAULT_PROMPT = (
    "Rate the aesthetic quality of this image on a scale from 1 to 5, where 1 is very poor "
    "and 5 is exceptional. Return only the integer score inside <answer></answer> tags, "
    "for example <answer>4</answer>."
)

_ANSWER_TAG_RE = re.compile(r"<answer>\s*([1-5])\s*</answer>", re.IGNORECASE)
_STRICT_DIGIT_RE = re.compile(r"^\s*([1-5])\s*$")


def default_photoagent_snapshot_dir() -> Path:
    return (
        Path.home()
        / ".cache"
        / "mygent"
        / "models"
        / PHOTOAGENT_MODEL_ID
        / PHOTOAGENT_REVISION
    )


def parse_photoagent_rating(raw_response: str) -> tuple[int | None, float | None, str]:
    """Strictly parse a 1-5 integer rating from PhotoAgent output.

    Returns (rating, normalized_linear_transform, parsing_status).
    normalized_linear_transform is strictly (rating - 1) / 4 — a mathematical
    transformation of the 1-5 rating, NOT a calibrated probability or confidence.
    """
    if not raw_response or not raw_response.strip():
        return None, None, "empty_response"

    match = _ANSWER_TAG_RE.search(raw_response)
    if match:
        rating = int(match.group(1))
        return rating, round((rating - 1) / 4.0, 4), "ok_answer_tag"

    # Reject out-of-range tags explicitly (e.g. <answer>6</answer> or <answer>0</answer>)
    if "<answer>" in raw_response.lower():
        return None, None, "invalid_answer_tag"

    # Only accept a bare single integer 1..5 if the whole trimmed output is just that digit.
    digit_match = _STRICT_DIGIT_RE.match(raw_response)
    if digit_match:
        rating = int(digit_match.group(1))
        return rating, round((rating - 1) / 4.0, 4), "ok_bare_digit"

    return None, None, "malformed_response"


@dataclass(frozen=True)
class PhotoAgentEvaluation:
    asset_id: str
    raw_response: str
    parsed_rating: int | None
    normalized_linear_transform: float | None
    parsing_status: str
    model_id: str
    model_revision: str
    quantization: str
    prompt_template_version: str
    duration_ms: int
    timestamp: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "asset_id": self.asset_id,
            "raw_response": self.raw_response,
            "parsed_rating": self.parsed_rating,
            "normalized_linear_transform": self.normalized_linear_transform,
            "normalized_label": "mathematical transform (rating - 1) / 4, not a calibrated probability",
            "parsing_status": self.parsing_status,
            "model_id": self.model_id,
            "model_revision": self.model_revision,
            "quantization": self.quantization,
            "prompt_template_version": self.prompt_template_version,
            "duration_ms": self.duration_ms,
            "timestamp": self.timestamp,
        }


class PhotoAgentAdapter:
    """Local cancellable adapter for PhotoAgent-UGC-Reward-7B-GGUF using llama-mtmd-cli."""

    def __init__(self, snapshot_dir: Path | None = None, timeout_s: float = 180.0) -> None:
        self.snapshot_dir = snapshot_dir or default_photoagent_snapshot_dir()
        self.timeout_s = timeout_s

    @property
    def model_path(self) -> Path:
        return self.snapshot_dir / "PhotoAgent-UGC-Reward-7B.Q4_K_M.gguf"

    @property
    def mmproj_path(self) -> Path:
        return self.snapshot_dir / "PhotoAgent-UGC-Reward-7B.mmproj-q8_0.gguf"

    def is_available(self) -> tuple[bool, str | None]:
        cli = _find_binary("llama-mtmd-cli")
        if not cli:
            return False, "llama-mtmd-cli not installed"
        if not self.model_path.exists():
            return False, f"Model file missing: {self.model_path.name}"
        if not self.mmproj_path.exists():
            return False, f"Projector file missing: {self.mmproj_path.name}"
        return True, None

    def evaluate_image(
        self,
        image_path: Path,
        *,
        asset_id: str,
        prompt: str = PHOTOAGENT_DEFAULT_PROMPT,
        cancel_event: threading.Event | None = None,
        ctx_size: int = 4096,
        max_tokens: int = 64,
        timeout_s: float | None = None,
    ) -> PhotoAgentEvaluation:
        ok, reason = self.is_available()
        if not ok:
            raise RuntimeError(f"PhotoAgent unavailable: {reason}")
        if not image_path.exists():
            raise FileNotFoundError(f"Image not found: {image_path}")

        cli = _find_binary("llama-mtmd-cli")
        assert cli is not None

        cmd = [
            cli,
            "-m",
            str(self.model_path),
            "--mmproj",
            str(self.mmproj_path),
            "--image",
            str(image_path),
            "-p",
            prompt,
            "-c",
            str(max(1024, min(int(ctx_size), 8192))),
            "-n",
            str(max(8, min(int(max_tokens), 256))),
            "--temp",
            "0",
        ]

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
                        proc.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                    raise AdapterCancelledError("PhotoAgent evaluation cancelled")
                if time.monotonic() > deadline:
                    proc.terminate()
                    try:
                        proc.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                    raise TimeoutError("PhotoAgent evaluation timed out")
                time.sleep(0.1)
            stdout, stderr = proc.communicate()
        finally:
            if proc.poll() is None:
                proc.kill()

        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        if proc.returncode != 0:
            raise RuntimeError(
                f"llama-mtmd-cli exited with {proc.returncode}: {(stderr or stdout)[-400:]}"
            )

        raw = (stdout or "").strip()
        rating, norm, parse_status = parse_photoagent_rating(raw)
        return PhotoAgentEvaluation(
            asset_id=asset_id,
            raw_response=raw[-2000:],
            parsed_rating=rating,
            normalized_linear_transform=norm,
            parsing_status=parse_status,
            model_id=PHOTOAGENT_MODEL_ID,
            model_revision=PHOTOAGENT_REVISION,
            quantization=PHOTOAGENT_QUANTIZATION,
            prompt_template_version=PHOTOAGENT_PROMPT_TEMPLATE_VERSION,
            duration_ms=elapsed_ms,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
