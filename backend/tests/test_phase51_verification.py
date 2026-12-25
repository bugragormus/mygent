"""Phase 5.1 comprehensive verification tests (V1-V4 deterministic matrix)."""

from __future__ import annotations

import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from studio.adapters.mock import MockAdapter
from studio.agents.runtime import AgentPermissionError
from studio.api.app import create_app
from studio.config import Settings
from studio.domain.models import Asset, Review, ReviewVerdict
from studio.storage.downloads import compute_snapshot_checksum
from studio.workflows.graph_schema import GraphPayload, validate_graph

TOKEN = "p51-verify-token-123"
HEADERS = {"Authorization": f"Bearer {TOKEN}"}


def _settings(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        cache_dir=tmp_path / "cache",
        session_token=TOKEN,
        worker_mode="mock",
        min_free_disk_gb=0.01,
    )


def _wait_run(client: TestClient, run_id: str, timeout_s: float = 10.0) -> dict:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        r = client.get(f"/graph-runs/{run_id}", headers=HEADERS).json()
        if r["status"] in {"succeeded", "awaiting_human_approval", "failed", "cancelled", "interrupted"}:
            return r
        time.sleep(0.05)
    raise AssertionError(f"Graph run {run_id} did not finish")


def test_tpl_quality_retry_outputs_typed_asset_id(tmp_path: Path) -> None:
    class _PassReviewer:
        def evaluate(self, brief, shot, asset: Asset, *, character=None) -> Review:
            return Review(asset_id=asset.id, verdict=ReviewVerdict.PASS, reviewer_model="stub-pass")

    app = create_app(_settings(tmp_path), adapter=MockAdapter(delay_s=0.01), reviewer=_PassReviewer())
    with TestClient(app) as client:
        r = client.post("/graphs/tpl-quality-retry/run", headers=HEADERS)
        assert r.status_code == 202
        done = _wait_run(client, r.json()["id"])
        assert done["status"] == "succeeded"
        n6 = done["node_states"]["n6"]
        assert n6["status"] == "succeeded"
        assert n6["asset_id"] is not None
        assert "{" not in n6["summary"]
        # Verify the emitted asset_id actually exists in SQLite.
        asset_resp = client.get(f"/assets/{n6['asset_id']}", headers=HEADERS)
        assert asset_resp.status_code == 200
        assert done["node_states"]["n5"]["status"] == "skipped"


def test_all_five_templates_execute_and_roundtrip_json(tmp_path: Path) -> None:
    app = create_app(_settings(tmp_path), adapter=MockAdapter(delay_s=0.01))
    with TestClient(app) as client:
        for tpl_id in [
            "tpl-text-to-image",
            "tpl-image-edit",
            "tpl-multi-agent-campaign",
            "tpl-character-production",
            "tpl-quality-retry",
        ]:
            wf = client.get(f"/graphs/{tpl_id}", headers=HEADERS).json()
            # JSON import/export round-trip validation
            raw = GraphPayload.model_validate(wf["graph"]).model_dump_json()
            reloaded = GraphPayload.model_validate_json(raw)
            assert validate_graph(reloaded).valid is True

            r = client.post(f"/graphs/{tpl_id}/run", headers=HEADERS)
            assert r.status_code == 202
            done = _wait_run(client, r.json()["id"])
            assert done["status"] in {"succeeded", "awaiting_human_approval"}, f"{tpl_id}: {done}"


def test_agent_disabled_and_project_memory_isolation(tmp_path: Path) -> None:
    app = create_app(_settings(tmp_path), adapter=MockAdapter())
    with TestClient(app) as client:
        p1 = client.post("/projects", headers=HEADERS, json={"name": "P1"}).json()["id"]
        p2 = client.post("/projects", headers=HEADERS, json={"name": "P2"}).json()["id"]

        client.post(
            "/agents/campaign-planner/memory",
            headers=HEADERS,
            json={"project_id": p1, "key": "tone", "value": "brutalist concrete"},
        )
        client.post(
            "/agents/campaign-planner/memory",
            headers=HEADERS,
            json={"project_id": p2, "key": "tone", "value": "soft pastel linen"},
        )

        m1 = client.get(f"/agents/campaign-planner/memory?project_id={p1}", headers=HEADERS).json()
        m2 = client.get(f"/agents/campaign-planner/memory?project_id={p2}", headers=HEADERS).json()
        assert any(x["value"] == "brutalist concrete" for x in m1)
        assert not any(x["value"] == "soft pastel linen" for x in m1)
        assert any(x["value"] == "soft pastel linen" for x in m2)

        # Disabled agent must be rejected at runtime.
        client.put("/agents/campaign-planner", headers=HEADERS, json={"enabled": False})
        with pytest.raises(AgentPermissionError):
            app.state.agent_runtime.run_logged(
                "campaign-planner",
                "plan_brief",
                lambda a, p: {"ok": True},
                input_payload={},
            )


def test_snapshot_integrity_detects_single_byte_corruption(tmp_path: Path) -> None:
    snap = tmp_path / "snap"
    snap.mkdir()
    w = snap / "weights.bin"
    w.write_bytes(b"valid-model-bytes")
    h1 = compute_snapshot_checksum(snap)
    w.write_bytes(b"valid-model-byteX")
    h2 = compute_snapshot_checksum(snap)
    assert h1 != h2
