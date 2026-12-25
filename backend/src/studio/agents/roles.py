"""Agent role protocols and typed plans for deterministic multi-agent orchestration."""

from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel, Field

from studio.domain.models import Asset, Character, GenerationRequest, Review, ReviewVerdict


class ShotSpec(BaseModel):
    index: int = Field(ge=1)
    title: str
    composition: str
    lighting: str
    prompt: str
    width: int = 512
    height: int = 512
    steps: int = 9
    seed: int = 42


class ProductionPlan(BaseModel):
    brief: str
    character_id: str | None = None
    model_id: str = "z-image-turbo-q4"
    shots: list[ShotSpec] = Field(min_length=1, max_length=12)
    constraints: list[str] = Field(default_factory=list)


class PlannerProtocol(Protocol):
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
    ) -> ProductionPlan: ...

    def revise_prompt(self, shot: ShotSpec, review: Review, attempt: int) -> str: ...


class ReviewerProtocol(Protocol):
    def evaluate(
        self,
        brief: str,
        shot: ShotSpec,
        asset: Asset,
        *,
        character: Character | None = None,
    ) -> Review: ...


_SHOT_VARIATIONS: list[tuple[str, str, str]] = [
    ("Hero establishing shot", "eye-level medium shot, centered subject with clean negative space", "soft natural window light"),
    ("Detail close-up", "tight close-up macro framing highlighting surface texture", "side directional daylight"),
    ("Lifestyle wide angle", "three-quarter wide angle showing environment and context", "warm diffused ambient light"),
    ("Overhead flat-lay", "top-down flat-lay composition with balanced props", "even soft overhead daylight"),
]


class RuleBasedPlanner:
    """Deterministic fallback planner (no external LLM required for tests/offline)."""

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
        clean_brief = brief.strip()
        # Avoid literal device phrase trap observed during M1 benchmark ("smartphone photo").
        sanitized_brief = clean_brief.replace("smartphone photo", "candid natural photography")

        character_clause = ""
        constraints = [
            "Synthetic provenance label required",
            "Human approval required before publish",
        ]
        if character is not None:
            parts = [p for p in [character.appearance, character.style] if p.strip()]
            if parts:
                character_clause = f", featuring fictional synthetic character ({', '.join(parts)})"
            constraints.append(f"Character profile: {character.name} (synthetic)")

        shots: list[ShotSpec] = []
        count = max(1, min(shot_count, 8))
        for i in range(count):
            title, comp, light = _SHOT_VARIATIONS[i % len(_SHOT_VARIATIONS)]
            prompt = f"{sanitized_brief}{character_clause}, {comp}, {light}"
            shots.append(
                ShotSpec(
                    index=i + 1,
                    title=title,
                    composition=comp,
                    lighting=light,
                    prompt=prompt,
                    width=width,
                    height=height,
                    steps=9,
                    seed=base_seed + i,
                )
            )
        return ProductionPlan(
            brief=clean_brief,
            character_id=character.id if character else None,
            model_id=model_id,
            shots=shots,
            constraints=constraints,
        )

    def revise_prompt(self, shot: ShotSpec, review: Review, attempt: int) -> str:
        guidance = "; ".join(review.suggested_changes[:2]) if review.suggested_changes else "sharper subject separation and cleaner framing"
        return f"{shot.prompt}, revision {attempt}: {guidance}"


class ManualFallbackReviewer:
    """Explicit non-hallucinating fallback when no VLM model is downloaded/enabled."""

    def evaluate(
        self,
        brief: str,
        shot: ShotSpec,
        asset: Asset,
        *,
        character: Character | None = None,
    ) -> Review:
        return Review(
            asset_id=asset.id,
            verdict=ReviewVerdict.MANUAL,
            issues=["VLM evaluator not configured; manual human review required."],
            evidence=[f"Asset {asset.id} generated ({asset.width}x{asset.height}, seed={asset.seed})"],
            suggested_changes=[],
            scores=None,  # Never fabricate quality scores
            reviewer_model="manual-fallback",
        )


def build_generation_request(
    plan: ProductionPlan,
    shot: ShotSpec,
    *,
    workflow_run_id: str,
    prompt_override: str | None = None,
    seed_offset: int = 0,
    idempotency_key: str | None = None,
) -> GenerationRequest:
    return GenerationRequest(
        model_id=plan.model_id,
        prompt=prompt_override or shot.prompt,
        width=shot.width,
        height=shot.height,
        steps=shot.steps,
        seed=shot.seed + seed_offset,
        character_id=plan.character_id,
        workflow_run_id=workflow_run_id,
        idempotency_key=idempotency_key,
    )
