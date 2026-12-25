"""Cancellable subprocess-isolated MLX-LM planner and MLX-VLM reviewer adapters."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Callable

from studio.adapters.base import AdapterCancelledError, AdapterError
from studio.adapters.routing import get_route, resolve_cached_snapshot
from studio.agents.roles import ProductionPlan, RuleBasedPlanner, ShotSpec
from studio.domain.models import Asset, Character, Review, ReviewVerdict

DEFAULT_PLANNER_MODEL = "mlx-community/Qwen3-4B-4bit"
DEFAULT_PLANNER_REVISION = "4dcb3d101c2a062e5c1d4bb173588c54ea6c4d25"
DEFAULT_REVIEWER_MODEL = "mlx-community/Qwen2.5-VL-7B-Instruct-4bit"
DEFAULT_REVIEWER_REVISION = "fdcc572e8b05ba9daeaf71be8c9e4267c826ff9b"


def _extract_json_block(text: str) -> str:
    fenced = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if fenced:
        return fenced.group(1).strip()
    start_arr = text.find("[")
    start_obj = text.find("{")
    if start_arr != -1 and (start_obj == -1 or start_arr < start_obj):
        end = text.rfind("]")
        if end > start_arr:
            return text[start_arr : end + 1]
    if start_obj != -1:
        end = text.rfind("}")
        if end > start_obj:
            return text[start_obj : end + 1]
    return text.strip()


def _terminate_process(proc: subprocess.Popen[str]) -> None:
    if proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)


def run_cancellable_cli(
    cmd: list[str],
    *,
    timeout_s: int,
    cancel_event: threading.Event | None = None,
) -> tuple[str, str]:
    """Run a CLI command with shell=False, active cancellation, and timeout."""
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
                raise AdapterCancelledError("Subprocess cancelled by user")
            if time.monotonic() > deadline:
                _terminate_process(proc)
                raise AdapterError("TIMEOUT", f"Subprocess exceeded {timeout_s}s.")
            time.sleep(0.15)
        stdout, stderr = proc.communicate(timeout=5)
    except Exception:
        _terminate_process(proc)
        raise

    if proc.returncode != 0:
        raise AdapterError(
            "WORKER_FAILED",
            f"Command exited with code {proc.returncode}: {(stderr or stdout)[-600:]}",
        )
    return stdout or "", stderr or ""


def _resolve_pinned_model(repo: str, revision: str) -> str:
    snap = resolve_cached_snapshot(repo, revision)
    return str(snap) if snap is not None else repo


class MlxLmPlanner:
    """Runs mlx_lm.generate in an isolated, cancellable subprocess."""

    def __init__(
        self,
        model: str = DEFAULT_PLANNER_MODEL,
        revision: str = DEFAULT_PLANNER_REVISION,
        executable: str | None = None,
        timeout_s: int = 120,
        acquire_slot: Callable[[threading.Event | None], object] | None = None,
    ) -> None:
        self.model = model
        self.revision = revision
        self._explicit_exe = executable
        self.timeout_s = timeout_s
        self._acquire_slot = acquire_slot
        self._fallback = RuleBasedPlanner()

    def _resolve_bin(self) -> str:
        if self._explicit_exe:
            return self._explicit_exe
        found = shutil.which("mlx_lm.generate")
        if found:
            return found
        fallback = Path.home() / ".local" / "bin" / "mlx_lm.generate"
        if fallback.exists():
            return str(fallback)
        raise FileNotFoundError("mlx_lm.generate not found")

    def plan(
        self,
        brief: str,
        *,
        model_id: str = "z-image-turbo-q4",
        shot_count: int = 3,
        character: Character | None = None,
        base_seed: int = 42,
        width: int = 512,
        height: int = 512,
        default_steps: int | None = None,
        cancel_event: threading.Event | None = None,
    ) -> ProductionPlan:
        char_note = ""
        constraints = [
            "Synthetic provenance label required",
            "Human approval required before publish",
        ]
        if character is not None:
            char_note = f" Character context (fictional synthetic): {character.appearance}, {character.style}."
            constraints.append(f"Character profile: {character.name} (synthetic)")

        steps = default_steps
        if steps is None:
            route = get_route("flux2-klein-4b" if "flux2" in model_id else "s3-dit-z-image-turbo")
            steps = route.default_steps if route else 9

        user_prompt = (
            f"Return ONLY a JSON array of {shot_count} distinct photography shots for the brief: "
            f'"{brief}".{char_note} '
            "Avoid literal camera-device phrases like 'smartphone photo'. "
            "Each item must have keys: title, composition, lighting, prompt."
        )
        model_ref = _resolve_pinned_model(self.model, self.revision)
        cmd = [
            self._resolve_bin(),
            "--model",
            model_ref,
            "--chat-template-config",
            '{"enable_thinking": false}',
            "--max-tokens",
            "600",
            "--temp",
            "0.2",
            "--prompt",
            user_prompt,
        ]
        if self._acquire_slot is not None:
            with self._acquire_slot(cancel_event):  # type: ignore[attr-defined]
                stdout, _ = run_cancellable_cli(
                    cmd, timeout_s=self.timeout_s, cancel_event=cancel_event
                )
        else:
            stdout, _ = run_cancellable_cli(
                cmd, timeout_s=self.timeout_s, cancel_event=cancel_event
            )

        raw_json = _extract_json_block(stdout)
        parsed = json.loads(raw_json)
        if not isinstance(parsed, list) or not parsed:
            raise ValueError("Planner did not return a non-empty JSON array")

        shots = [
            ShotSpec(
                index=idx,
                title=str(item["title"]),
                composition=str(item["composition"]),
                lighting=str(item["lighting"]),
                prompt=str(item["prompt"]),
                width=width,
                height=height,
                steps=steps,
                seed=base_seed + idx - 1,
            )
            for idx, item in enumerate(parsed[:shot_count], start=1)
        ]
        return ProductionPlan(
            brief=brief.strip(),
            character_id=character.id if character else None,
            model_id=model_id,
            shots=shots,
            constraints=constraints,
        )

    def revise_prompt(self, shot: ShotSpec, review: Review, attempt: int) -> str:
        return self._fallback.revise_prompt(shot, review, attempt)


class MlxVlmReviewer:
    """Runs mlx_vlm.generate in an isolated, cancellable subprocess."""

    def __init__(
        self,
        assets_dir: Path,
        model: str = DEFAULT_REVIEWER_MODEL,
        revision: str = DEFAULT_REVIEWER_REVISION,
        executable: str | None = None,
        timeout_s: int = 180,
        acquire_slot: Callable[[threading.Event | None], object] | None = None,
    ) -> None:
        self.assets_dir = assets_dir
        self.model = model
        self.revision = revision
        self._explicit_exe = executable
        self.timeout_s = timeout_s
        self._acquire_slot = acquire_slot

    def _resolve_bin(self) -> str:
        if self._explicit_exe:
            return self._explicit_exe
        found = shutil.which("mlx_vlm.generate")
        if found:
            return found
        fallback = Path.home() / ".local" / "bin" / "mlx_vlm.generate"
        if fallback.exists():
            return str(fallback)
        raise FileNotFoundError("mlx_vlm.generate not found")

    def evaluate(
        self,
        brief: str,
        shot: ShotSpec,
        asset: Asset,
        *,
        character: Character | None = None,
        cancel_event: threading.Event | None = None,
    ) -> Review:
        from studio.storage.assets import safe_resolve

        image_path = safe_resolve(self.assets_dir, asset.relative_path)
        char_clause = ""
        if character is not None:
            char_clause = f' Expected synthetic character appearance: "{character.appearance}", style: "{character.style}".'
        prompt = (
            f'You are a photo QA reviewer. The brief was: "{brief}". '
            f'Shot goal: "{shot.title}" ({shot.composition}, {shot.lighting}).{char_clause} '
            'Return ONLY a JSON object with keys: verdict ("pass" or "retry" or "manual"), '
            "issues (list of strings), evidence (list of strings), suggested_changes (list of strings)."
        )
        model_ref = _resolve_pinned_model(self.model, self.revision)
        cmd = [
            self._resolve_bin(),
            "--model",
            model_ref,
            "--image",
            str(image_path),
            "--max-tokens",
            "350",
            "--temperature",
            "0.1",
            "--prompt",
            prompt,
        ]
        if self._acquire_slot is not None:
            with self._acquire_slot(cancel_event):  # type: ignore[attr-defined]
                stdout, _ = run_cancellable_cli(
                    cmd, timeout_s=self.timeout_s, cancel_event=cancel_event
                )
        else:
            stdout, _ = run_cancellable_cli(
                cmd, timeout_s=self.timeout_s, cancel_event=cancel_event
            )

        data = json.loads(_extract_json_block(stdout))
        verdict = ReviewVerdict(str(data.get("verdict", "manual")).lower())
        return Review(
            asset_id=asset.id,
            verdict=verdict,
            issues=[str(x) for x in data.get("issues", [])],
            evidence=[str(x) for x in data.get("evidence", [])],
            suggested_changes=[str(x) for x in data.get("suggested_changes", [])],
            scores=None,
            reviewer_model=self.model,
        )
