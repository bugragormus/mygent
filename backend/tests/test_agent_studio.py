"""Tests for M3.2 Agent Studio: templates, CRUD, project-scoped memory, permissions, execution logs."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from studio.adapters.mock import MockAdapter
from studio.agents.runtime import AgentPermissionError
from studio.api.app import create_app
from studio.config import Settings

TOKEN = "agent-test-token-123"
HEADERS = {"Authorization": f"Bearer {TOKEN}"}


def _settings(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        cache_dir=tmp_path / "cache",
        session_token=TOKEN,
        worker_mode="mock",
        min_free_disk_gb=0.01,
    )


def test_default_eight_agent_templates_seeded(tmp_path: Path) -> None:
    app = create_app(_settings(tmp_path), adapter=MockAdapter())
    with TestClient(app) as client:
        agents = client.get("/agents", headers=HEADERS).json()
        roles = {a["role"] for a in agents}
        assert len(agents) == 12
        assert roles == {
            "creative_direction",
            "campaign_planning",
            "prompt_engineering",
            "character_consistency",
            "image_generation",
            "visual_quality_review",
            "ugc_evaluation",
            "prompt_revision",
            "script_writing",
            "voice_direction",
            "narration_production",
            "dialogue_production",
        }


def test_agent_crud_and_model_validation(tmp_path: Path) -> None:
    app = create_app(_settings(tmp_path), adapter=MockAdapter())
    with TestClient(app) as client:
        bad = client.post(
            "/agents",
            headers=HEADERS,
            json={"name": "Bad", "role": "custom", "model_id": "missing-model"},
        )
        assert bad.status_code == 400

        created = client.post(
            "/agents",
            headers=HEADERS,
            json={
                "name": "Brand Stylist",
                "role": "creative_direction",
                "system_prompt": "Always favor earthy tones.",
                "model_id": "qwen3-4b-4bit",
                "runtime": "mlx-lm",
                "allowed_tools": ["plan_brief"],
                "max_retries": 3,
                "execution_budget_s": 90,
            },
        )
        assert created.status_code == 201
        agent_id = created.json()["id"]

        updated = client.put(
            f"/agents/{agent_id}",
            headers=HEADERS,
            json={"system_prompt": "Favor warm minimalist editorial style.", "max_retries": 1},
        )
        assert updated.status_code == 200
        assert updated.json()["max_retries"] == 1
        assert "editorial" in updated.json()["system_prompt"]

        deleted = client.delete(f"/agents/{agent_id}", headers=HEADERS)
        assert deleted.status_code == 200
        assert client.get(f"/agents/{agent_id}", headers=HEADERS).status_code == 404


def test_agent_memory_and_runtime_permission_enforcement(tmp_path: Path) -> None:
    app = create_app(_settings(tmp_path), adapter=MockAdapter())
    with TestClient(app) as client:
        mem = client.post(
            "/agents/campaign-planner/memory",
            headers=HEADERS,
            json={"key": "brand_tone", "value": "warm Nordic ceramics"},
        )
        assert mem.status_code == 201

        rt = app.state.agent_runtime
        seen_prompt: list[str] = []

        def ok_fn(agent, effective_prompt: str) -> dict:
            seen_prompt.append(effective_prompt)
            return {"ok": True, "model": agent.model_id}

        output, log = rt.run_logged(
            "campaign-planner",
            "plan_brief",
            ok_fn,
            input_payload={"brief": "coffee mug"},
            use_heavy_slot=True,
        )
        assert output["ok"] is True
        assert "warm Nordic ceramics" in seen_prompt[0]
        assert log.status == "succeeded"

        # Disallowed tool must be rejected AND logged!
        with pytest.raises(AgentPermissionError):
            rt.run_logged(
                "campaign-planner",
                "execute_shell",
                ok_fn,
                input_payload={"cmd": "whoami"},
            )

        logs = client.get("/agents/campaign-planner/executions", headers=HEADERS).json()
        assert len(logs) == 2
        statuses = {l["status"] for l in logs}
        assert statuses == {"succeeded", "rejected"}
