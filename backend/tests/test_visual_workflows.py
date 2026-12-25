"""Tests for Phase 5 Visual Workflow Studio: catalog, validation, cycles, execution, branching, publish, recovery."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from studio.adapters.mock import MockAdapter
from studio.api.app import create_app
from studio.config import Settings
from studio.domain.models import Asset, Review, ReviewVerdict
from studio.workflows.graph_schema import (
    NODE_CATALOG,
    GraphEdge,
    GraphNode,
    GraphPayload,
    GraphRunRecord,
    validate_graph,
)

TOKEN = "p5-graph-token-123"
HEADERS = {"Authorization": f"Bearer {TOKEN}"}


def _settings(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        cache_dir=tmp_path / "cache",
        session_token=TOKEN,
        worker_mode="mock",
        min_free_disk_gb=0.01,
    )


def _wait_graph_run(client: TestClient, run_id: str, timeout_s: float = 10.0) -> dict:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        r = client.get(f"/graph-runs/{run_id}", headers=HEADERS).json()
        if r["status"] in {"succeeded", "awaiting_human_approval", "failed", "cancelled", "interrupted"}:
            return r
        time.sleep(0.05)
    raise AssertionError(f"Graph run {run_id} did not terminate in time")


def test_catalog_has_14_supported_nodes_and_5_valid_templates(tmp_path: Path) -> None:
    assert len(NODE_CATALOG) == 22
    app = create_app(_settings(tmp_path), adapter=MockAdapter())
    with TestClient(app) as client:
        graphs = client.get("/graphs", headers=HEADERS).json()
        tpl_ids = {g["id"] for g in graphs if g["is_template"]}
        assert tpl_ids == {
            "tpl-text-to-image",
            "tpl-image-edit",
            "tpl-multi-agent-campaign",
            "tpl-character-production",
            "tpl-quality-retry",
            "tpl-ugc-production-enhanced",
            "tpl-ugc-image-voice-campaign",
        }
        for tid in tpl_ids:
            res = client.post(f"/graphs/{tid}/validate", headers=HEADERS).json()
            assert res["valid"] is True, f"Template {tid} failed validation: {res['errors']}"


def test_validator_rejects_cycles_and_bad_port_types() -> None:
    # Arbitrary cycle rejected
    cyc = GraphPayload(
        nodes=[
            GraphNode(id="a", type="prompt_generation", label="A"),
            GraphNode(id="b", type="prompt_generation", label="B"),
        ],
        edges=[
            GraphEdge(id="e1", source_node_id="a", source_port="prompt", target_node_id="b", target_port="text"),
            GraphEdge(id="e2", source_node_id="b", source_port="prompt", target_node_id="a", target_port="text"),
        ],
    )
    res_c = validate_graph(cyc)
    assert res_c.valid is False
    assert any("CYCLE_DETECTED" in e for e in res_c.errors)

    # Incompatible port type (text -> image) rejected
    bad = GraphPayload(
        nodes=[
            GraphNode(id="n1", type="text_input", label="Prompt", params={"text": "hi"}),
            GraphNode(id="n2", type="asset_output", label="Out"),
        ],
        edges=[
            GraphEdge(id="e1", source_node_id="n1", source_port="text", target_node_id="n2", target_port="image"),
        ],
    )
    res_b = validate_graph(bad)
    assert res_b.valid is False
    assert any("incompatible port types" in e for e in res_b.errors)


def test_publish_immutability_and_duplicate_version(tmp_path: Path) -> None:
    app = create_app(_settings(tmp_path), adapter=MockAdapter())
    with TestClient(app) as client:
        dup = client.post("/graphs/tpl-text-to-image/duplicate", headers=HEADERS)
        assert dup.status_code == 201
        gid = dup.json()["id"]
        assert dup.json()["status"] == "draft"

        pub = client.post(f"/graphs/{gid}/publish", headers=HEADERS)
        assert pub.status_code == 200
        assert pub.json()["status"] == "published"

        # Published version is immutable
        edit_blocked = client.put(f"/graphs/{gid}", headers=HEADERS, json={"name": "Mutated"})
        assert edit_blocked.status_code == 409

        # Deleting a protected template fails
        assert client.delete("/graphs/tpl-text-to-image", headers=HEADERS).status_code == 404


def test_execute_conditional_branches_both_paths(tmp_path: Path) -> None:
    class _PassReviewer:
        def evaluate(self, brief, shot, asset: Asset, *, character=None) -> Review:
            return Review(asset_id=asset.id, verdict=ReviewVerdict.PASS, reviewer_model="stub-pass")

    class _RetryReviewer:
        def evaluate(self, brief, shot, asset: Asset, *, character=None) -> Review:
            return Review(asset_id=asset.id, verdict=ReviewVerdict.RETRY, issues=["too dark"], suggested_changes=["brighter"], reviewer_model="stub-retry")

    # True branch: n6 runs, n5 (revise) is skipped!
    app_pass = create_app(_settings(tmp_path / "pass"), adapter=MockAdapter(delay_s=0.01), reviewer=_PassReviewer())
    with TestClient(app_pass) as client:
        r = client.post("/graphs/tpl-quality-retry/run", headers=HEADERS)
        assert r.status_code == 202
        done = _wait_graph_run(client, r.json()["id"])
        assert done["status"] == "succeeded"
        assert done["node_states"]["n6"]["status"] == "succeeded"
        assert done["node_states"]["n5"]["status"] == "skipped"

    # False branch: n5 (revise) runs, n6 (output) is skipped!
    app_retry = create_app(_settings(tmp_path / "retry"), adapter=MockAdapter(delay_s=0.01), reviewer=_RetryReviewer())
    with TestClient(app_retry) as client:
        r = client.post("/graphs/tpl-quality-retry/run", headers=HEADERS)
        assert r.status_code == 202
        done = _wait_graph_run(client, r.json()["id"])
        assert done["status"] == "succeeded"
        assert done["node_states"]["n5"]["status"] == "succeeded"
        assert done["node_states"]["n6"]["status"] == "skipped"


def test_graph_restart_recovery_and_human_approval(tmp_path: Path) -> None:
    app = create_app(_settings(tmp_path), adapter=MockAdapter(delay_s=0.01))
    with TestClient(app) as client:
        # Run multi-agent campaign template -> halts at awaiting_human_approval!
        r = client.post("/graphs/tpl-multi-agent-campaign/run", headers=HEADERS)
        assert r.status_code == 202
        done = _wait_graph_run(client, r.json()["id"])
        assert done["status"] == "awaiting_human_approval"
        assert done["node_states"]["n5"]["status"] == "awaiting_human_approval"

        # Simulate crash recovery for running graph run
        stale = app.state.repo.graphs.create_run(
            GraphRunRecord(graph_id="tpl-text-to-image", graph_version=1, status="running")
        )
        recovered = app.state.repo.recover_interrupted_jobs()
        assert recovered >= 1
        assert app.state.repo.graphs.get_run(stale.id).status == "interrupted"  # type: ignore[union-attr]
