"""Structured visual QA assessment separating measured metrics from subjective VLM output."""

from __future__ import annotations

from pydantic import BaseModel, Field

from studio.domain.models import Asset, Review, ReviewVerdict


class SubjectiveAssessment(BaseModel):
    """Model-generated subjective judgments (uncalibrated — never presented as ground truth)."""

    prompt_adherence: str = "not_evaluated"
    composition: str = "not_evaluated"
    artifacts: str = "not_evaluated"
    character_consistency: str = "not_evaluated"
    ugc_realism: str = "not_evaluated"


class MeasuredMetrics(BaseModel):
    """Objectively measured technical properties of the generated asset."""

    width: int
    height: int
    byte_size: int
    sha256: str
    peak_mlx_memory_mb: float | None = None


class DetailedEvaluationReport(BaseModel):
    asset_id: str
    verdict: ReviewVerdict
    reviewer_model: str
    measured_metrics: MeasuredMetrics
    subjective_assessment: SubjectiveAssessment
    issues: list[str] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)
    suggested_changes: list[str] = Field(default_factory=list)


def build_detailed_report(asset: Asset, review: Review) -> DetailedEvaluationReport:
    return DetailedEvaluationReport(
        asset_id=asset.id,
        verdict=review.verdict,
        reviewer_model=review.reviewer_model,
        measured_metrics=MeasuredMetrics(
            width=asset.width,
            height=asset.height,
            byte_size=asset.byte_size,
            sha256=asset.sha256,
            peak_mlx_memory_mb=asset.params.get("peak_mlx_memory_mb"),
        ),
        subjective_assessment=SubjectiveAssessment(),
        issues=review.issues,
        evidence=review.evidence,
        suggested_changes=review.suggested_changes,
    )
