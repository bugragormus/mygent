"""P6.0 — Close remaining Phase 5 acceptance criteria (failing branch, regeneration,
human approval continuation, cancellation, version persistence & reopening).
"""

from __future__ import annotations

import threading
import time
from pathlib import Path

from fastapi.testclient import TestClient

from studio.adapters.mock import MockAdapter
from studio.api.app import create_app
from studio.config import Settings
from studio.workflows.graph_executor import GraphExecutor
from studio.workflows.graph_schema import (
    GraphEdge,
    GraphNode,
    GraphPayload,
    GraphRunRecord,
)


def _make_settings(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        cache_dir=tmp_path / "cache",
        session_token="p60-token",
        worker_mode="mock",
        agent_mode="manual",
        min_free_disk_gb=0.0,
    )


from studio.agents.roles import ShotSpec
from studio.domain.models import Asset, Character, Review, ReviewVerdict


class _AlwaysFailReviewer:
    def __init__(self) -> None:
        self.calls = 0

    def evaluate(
        self,
        brief: str,
        shot: ShotSpec,
        asset: Asset,
        *,
        character: Character | None = None,
    ) -> Review:
        self.calls += 1
        return Review(
            asset_id=asset.id,
            workflow_run_id=shot.id,
            reviewer_model="mock-fail-vlm",
            verdict=ReviewVerdict.FAIL,
            notes="composition_off: Center subject and soften shadows",
        )


class _TrackingPlanner:
    def __init__(self) -> None:
        self.revise_calls = 0

    def plan_shots(self, brief: str, shot_count: int = 1, character: Character | None = None):
        return [
            ShotSpec(
                brief=brief,
                prompt=f"shot for {brief}",
                aspect_ratio="1:1",
                seed=42,
            )
        ]

    def revise_prompt(
        self,
        brief: str,
        current_prompt: str,
        feedback: str,
        *,
        character: Character | None = None,
    ) -> str:
        self.revise_calls += 1
        return f"{current_prompt}, revised #{self.revise_calls} ({feedback})"


def test_failing_quality_branch_triggers_prompt_revision_and_bounded_output(tmp_path: Path) -> None:
    cfg = _make_settings(tmp_path)
    app = create_app(cfg, adapter=MockAdapter())
    with TestClient(app):
        repo = app.state.repo
        reviewer = _AlwaysFailReviewer()
        planner = _TrackingPlanner()
        from studio.agents.runtime import AgentRuntimeService

        agent_rt = AgentRuntimeService(
            repo=repo,
            scheduler=app.state.scheduler,
        )
        executor = GraphExecutor(
            repo=repo,
            scheduler=app.state.scheduler,
            agent_runtime=agent_rt,
            planner=planner,
            reviewer=reviewer,
            job_timeout_s=10.0,
        )
        tpl = repo.graphs.get_workflow("tpl-quality-retry")
        assert tpl is not None
        run = GraphRunRecord(graph_id=tpl.id, graph_version=tpl.version)
        repo.graphs.create_run(run)
        done = executor.execute(tpl, existing_run=run, cancel_event=threading.Event())

    assert done.status == "succeeded", done.error_message
    assert done.node_states["n4"].summary == "Branch -> false"
    assert done.node_states["n5"].status == "succeeded"
    assert planner.revise_calls == 1
    assert reviewer.calls == 1


def test_human_approval_node_pauses_and_approves_asset(tmp_path: Path) -> None:
    cfg = _make_settings(tmp_path)
    app = create_app(cfg, adapter=MockAdapter())
    headers = {"Authorization": "Bearer p60-token"}
    with TestClient(app) as client:
        r = client.post("/graphs/tpl-multi-agent-campaign/run", headers=headers)
        assert r.status_code == 202
        run_id = r.json()["id"]
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            data = client.get(f"/graph-runs/{run_id}", headers=headers).json()
            if data["status"] == "awaiting_human_approval":
                break
            time.sleep(0.05)
        assert data["status"] == "awaiting_human_approval"
        assert data["node_states"]["n5"]["status"] == "awaiting_human_approval"

        # Approve via /graph-runs/{run_id}/approve and verify continuation to succeeded
        appr = client.post(
            f"/graph-runs/{run_id}/approve",
            headers=headers,
            json={"approved": True, "commercial_export_requested": False, "note": "M0 approval"},
        )
        assert appr.status_code == 200, appr.text
        assert appr.json()["status"] == "succeeded"
        assert appr.json()["node_states"]["n5"]["status"] == "succeeded"

        # Duplicate approval must return 409 Conflict (no duplicate execution)
        dup = client.post(
            f"/graph-runs/{run_id}/approve",
            headers=headers,
            json={"approved": True, "note": "duplicate"},
        )
        assert dup.status_code == 409

        # Rejection test on a fresh run
        r2 = client.post("/graphs/tpl-multi-agent-campaign/run", headers=headers)
        assert r2.status_code == 202
        run2 = r2.json()["id"]
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            d2 = client.get(f"/graph-runs/{run2}", headers=headers).json()
            if d2["status"] == "awaiting_human_approval":
                break
            time.sleep(0.05)
        rej = client.post(
            f"/graph-runs/{run2}/approve",
            headers=headers,
            json={"approved": False, "note": "M0 rejection"},
        )
        assert rej.status_code == 200, rej.text
        assert rej.json()["status"] == "cancelled"
        assert rej.json()["node_states"]["n5"]["status"] == "cancelled"


def test_workflow_version_persistence_and_reopening(tmp_path: Path) -> None:
    cfg = _make_settings(tmp_path)
    headers = {"Authorization": "Bearer p60-token"}
    payload = GraphPayload(
        nodes=[
            GraphNode(id="n1", type="text_input", label="Brief", params={"text": "Ceramic vase"}),
            GraphNode(id="n2", type="image_generation", label="Gen", params={"model_id": "z-image-turbo-q4"}),
            GraphNode(id="n3", type="asset_output", label="Out"),
        ],
        edges=[
            GraphEdge(id="e1", source_node_id="n1", source_port="text", target_node_id="n2", target_port="prompt"),
            GraphEdge(id="e2", source_node_id="n2", source_port="image", target_node_id="n3", target_port="image"),
        ],
    )
    app1 = create_app(cfg, adapter=MockAdapter())
    with TestClient(app1) as c1:
        created = c1.post(
            "/graphs",
            headers=headers,
            json={"name": "Reopen Test", "description": "v1 draft", "graph": payload.model_dump(mode="json")},
        )
        assert created.status_code == 201
        gid = created.json()["id"]
        pub = c1.post(f"/graphs/{gid}/publish", headers=headers)
        assert pub.status_code == 200, pub.text
        assert pub.json()["status"] == "published"

    app2 = create_app(cfg, adapter=MockAdapter())
    with TestClient(app2) as c2:
        reopened = c2.get(f"/graphs/{gid}", headers=headers)
        assert reopened.status_code == 200
        assert reopened.json()["name"] == "Reopen Test"
        assert reopened.json()["status"] == "published"
        assert len(reopened.json()["graph"]["nodes"]) == 3
        assert len(reopened.json()["graph"]["edges"]) == 2
