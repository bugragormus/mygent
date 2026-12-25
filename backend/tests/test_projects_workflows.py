"""Tests for M3.5 Project Management & versioned WorkflowDefinition schemas."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from studio.adapters.mock import MockAdapter
from studio.api.app import create_app
from studio.config import Settings
from studio.workflows.schema import WorkflowDefinition, WorkflowStepSpec

TOKEN = "proj-test-token-123"
HEADERS = {"Authorization": f"Bearer {TOKEN}"}


def _settings(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        cache_dir=tmp_path / "cache",
        session_token=TOKEN,
        worker_mode="mock",
        min_free_disk_gb=0.01,
    )


def test_workflow_definition_schema_validation() -> None:
    # Invalid entry_step_id
    with pytest.raises(ValueError):
        WorkflowDefinition(
            name="Bad",
            entry_step_id="missing",
            steps=[WorkflowStepSpec(id="plan", agent_id="campaign-planner", capability="planning")],
        )
    # Invalid transition target
    with pytest.raises(ValueError):
        WorkflowDefinition(
            name="BadTransition",
            entry_step_id="plan",
            steps=[
                WorkflowStepSpec(
                    id="plan",
                    agent_id="campaign-planner",
                    capability="planning",
                    on_success="nonexistent",
                )
            ],
        )


def test_projects_crud_assignments_and_default_workflow(tmp_path: Path) -> None:
    app = create_app(_settings(tmp_path), adapter=MockAdapter())
    with TestClient(app) as client:
        # Default versioned workflow seeded automatically
        wfs = client.get("/workflow-definitions", headers=HEADERS).json()
        assert any(w["id"] == "campaign-standard-v1" for w in wfs)

        # Create, update, assign, list assets, delete project
        p = client.post(
            "/projects",
            headers=HEADERS,
            json={"name": "Autumn Ceramics", "description": "Q4 campaign"},
        )
        assert p.status_code == 201
        pid = p.json()["id"]

        upd = client.put(
            f"/projects/{pid}",
            headers=HEADERS,
            json={"description": "Updated Q4 campaign"},
        )
        assert upd.status_code == 200
        assert upd.json()["description"] == "Updated Q4 campaign"

        assign = client.post(
            f"/projects/{pid}/assignments",
            headers=HEADERS,
            json={"kind": "agents", "target_id": "campaign-planner"},
        )
        assert assign.status_code == 201
        assert "campaign-planner" in assign.json()["agents"]

        read_assign = client.get(f"/projects/{pid}/assignments", headers=HEADERS)
        assert read_assign.status_code == 200
        assert "campaign-planner" in read_assign.json()["agents"]

        assets = client.get(f"/projects/{pid}/assets", headers=HEADERS).json()
        assert assets == []

        assert client.delete(f"/projects/{pid}", headers=HEADERS).status_code == 200
