"""Subprocess-isolated MLX-LM planner and MLX-VLM reviewer adapters (shell=False)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

from studio.agents.roles import ProductionPlan, RuleBasedPlanner, ShotSpec
from studio.domain.models import Asset, Character, Review, ReviewVerdict

DEFAULT_PLANNER_MODEL = "mlx-community/Qwen3-4B-4bit"
DEFAULT_REVIEWER_MODEL = "mlx-community/Qwen2.5-VL-7B-Instruct-4bit"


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


class MlxLmPlanner:
    """Runs mlx_lm.generate in an isolated subprocess so memory is reclaimed on exit."""

    def __init__(
        self,
        model: str = DEFAULT_PLANNER_MODEL,
        executable: str | None = None,
        timeout_s: int = 120,
    ) -> None:
        self.model = model
        self._explicit_exe = executable
        self.timeout_s = timeout_s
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
    ) -> ProductionPlan:
        char_note = ""
        constraints = [
            "Synthetic provenance label required",
            "Human approval required before publish",
        ]
        if character is not None:
            char_note = f" Character context (fictional synthetic): {character.appearance}, {character.style}."
            constraints.append(f"Character profile: {character.name} (synthetic)")

        user_prompt = (
            f"Return ONLY a JSON array of {shot_count} distinct photography shots for the brief: "
            f'"{brief}".{char_note} '
            "Avoid literal camera-device phrases like 'smartphone photo'. "
            "Each item must have keys: title, composition, lighting, prompt."
        )
        cmd = [
            self._resolve_bin(),
            "--model",
            self.model,
            "--chat-template-config",
            '{"enable_thinking": false}',
            "--max-tokens",
            "600",
            "--temp",
            "0.2",
            "--prompt",
            user_prompt,
        ]
        proc = subprocess.run(
            cmd,
            shell=False,
            capture_output=True,
            text=True,
            timeout=self.timeout_s,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"mlx_lm.generate failed: {proc.stderr[-500:]}")

        raw_json = _extract_json_block(proc.stdout)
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
                steps=9,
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
    """Runs mlx_vlm.generate in an isolated subprocess and validates strict JSON."""

    def __init__(
        self,
        assets_dir: Path,
        model: str = DEFAULT_REVIEWER_MODEL,
        executable: str | None = None,
        timeout_s: int = 180,
    ) -> None:
        self.assets_dir = assets_dir
        self.model = model
        self._explicit_exe = executable
        self.timeout_s = timeout_s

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
    ) -> Review:
        from studio.storage.assets import safe_resolve

        image_path = safe_resolve(self.assets_dir, asset.relative_path)
        prompt = (
            f'You are a photo QA reviewer. The brief was: "{brief}". '
            f'Shot goal: "{shot.title}" ({shot.composition}, {shot.lighting}). '
            'Return ONLY a JSON object with keys: verdict ("pass" or "retry" or "manual"), '
            "issues (list of strings), evidence (list of strings), suggested_changes (list of strings)."
        )
        cmd = [
            self._resolve_bin(),
            "--model",
            self.model,
            "--image",
            str(image_path),
            "--max-tokens",
            "350",
            "--temperature",
            "0.1",
            "--prompt",
            prompt,
        ]
        proc = subprocess.run(
            cmd,
            shell=False,
            capture_output=True,
            text=True,
            timeout=self.timeout_s,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"mlx_vlm.generate failed: {proc.stderr[-500:]}")

        data = json.loads(_extract_json_block(proc.stdout))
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
