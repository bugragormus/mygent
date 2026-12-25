"""Versioned, validated workflow definition schemas (M3.5)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, model_validator

from studio.domain.models import SCHEMA_VERSION, new_id, utc_now

TERMINAL_STATES = {"human_review", "done", "failed", "cancelled"}


class WorkflowStepSpec(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    agent_id: str = Field(min_length=1, max_length=120)
    capability: str = Field(min_length=1, max_length=64)
    inputs: dict[str, Any] = Field(default_factory=dict)
    outputs: list[str] = Field(default_factory=list)
    on_success: str = "human_review"
    on_retry: str | None = None
    on_failure: str = "human_review"
    max_retries: int = Field(default=2, ge=0, le=5)


class WorkflowDefinition(BaseModel):
    id: str = Field(default_factory=new_id)
    name: str = Field(min_length=1, max_length=120)
    version: int = Field(default=1, ge=1)
    description: str = ""
    entry_step_id: str
    steps: list[WorkflowStepSpec] = Field(min_length=1)
    schema_version: int = SCHEMA_VERSION
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def validate_graph(self) -> "WorkflowDefinition":
        ids = {s.id for s in self.steps}
        if len(ids) != len(self.steps):
            raise ValueError("Duplicate step ids in workflow definition")
        if self.entry_step_id not in ids:
            raise ValueError(f"entry_step_id '{self.entry_step_id}' not found in steps")
        valid_targets = ids | TERMINAL_STATES
        for s in self.steps:
            if s.on_success not in valid_targets:
                raise ValueError(f"Step '{s.id}' has invalid on_success target '{s.on_success}'")
            if s.on_failure not in valid_targets:
                raise ValueError(f"Step '{s.id}' has invalid on_failure target '{s.on_failure}'")
            if s.on_retry is not None and s.on_retry not in valid_targets:
                raise ValueError(f"Step '{s.id}' has invalid on_retry target '{s.on_retry}'")
        return self


def default_workflow_definition() -> WorkflowDefinition:
    return WorkflowDefinition(
        id="campaign-standard-v1",
        name="Standard Multi-Agent Campaign",
        version=1,
        description="Plans diverse shots with Qwen3-4B, generates via Z-Image Turbo, evaluates via Qwen2.5-VL, bounded retry up to 2, human approval required.",
        entry_step_id="plan",
        steps=[
            WorkflowStepSpec(
                id="plan",
                agent_id="campaign-planner",
                capability="planning",
                outputs=["production_plan"],
                on_success="generate",
                on_failure="failed",
                max_retries=1,
            ),
            WorkflowStepSpec(
                id="generate",
                agent_id="image-generator",
                capability="text-to-image",
                outputs=["asset"],
                on_success="review",
                on_failure="human_review",
                max_retries=1,
            ),
            WorkflowStepSpec(
                id="review",
                agent_id="visual-quality-reviewer",
                capability="vision-review",
                outputs=["review"],
                on_success="human_review",
                on_retry="revise",
                on_failure="human_review",
                max_retries=0,
            ),
            WorkflowStepSpec(
                id="revise",
                agent_id="prompt-reviser",
                capability="prompt-revision",
                outputs=["revised_prompt"],
                on_success="generate",
                on_failure="human_review",
                max_retries=2,
            ),
        ],
    )
