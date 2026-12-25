"""Repository mixin/helpers for M3.2 Agent Studio, M3.4 Character v2, and M3.5 Projects/Workflows."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

from studio.agents.templates import default_agent_templates
from studio.domain.models import AgentExecutionLog, AgentMemoryEntry, AgentProfile


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _iso(dt: datetime) -> str:
    return dt.isoformat()


class AgentStore:
    def __init__(self, conn: sqlite3.Connection, lock) -> None:
        self.conn = conn
        self._lock = lock
        self.seed_templates()

    def seed_templates(self) -> None:
        with self._lock, self.conn:
            for a in default_agent_templates():
                self.conn.execute(
                    """
                    INSERT OR IGNORE INTO agents (
                        id, name, description, role, system_prompt, model_id, runtime,
                        allowed_tools, capabilities, input_schema, output_schema, params,
                        max_retries, execution_budget_s, enabled, is_template,
                        schema_version, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        a.id,
                        a.name,
                        a.description,
                        a.role,
                        a.system_prompt,
                        a.model_id,
                        a.runtime,
                        json.dumps(a.allowed_tools),
                        json.dumps(a.capabilities),
                        json.dumps(a.input_schema),
                        json.dumps(a.output_schema),
                        json.dumps(a.params),
                        a.max_retries,
                        a.execution_budget_s,
                        int(a.enabled),
                        int(a.is_template),
                        a.schema_version,
                        _iso(a.created_at),
                        _iso(a.updated_at),
                    ),
                )

    def _row_to_agent(self, r: sqlite3.Row) -> AgentProfile:
        return AgentProfile(
            id=r["id"],
            name=r["name"],
            description=r["description"],
            role=r["role"],
            system_prompt=r["system_prompt"],
            model_id=r["model_id"],
            runtime=r["runtime"],
            allowed_tools=json.loads(r["allowed_tools"]),
            capabilities=json.loads(r["capabilities"]),
            input_schema=json.loads(r["input_schema"]),
            output_schema=json.loads(r["output_schema"]),
            params=json.loads(r["params"]),
            max_retries=r["max_retries"],
            execution_budget_s=r["execution_budget_s"],
            enabled=bool(r["enabled"]),
            is_template=bool(r["is_template"]),
            schema_version=r["schema_version"],
            created_at=datetime.fromisoformat(r["created_at"]),
            updated_at=datetime.fromisoformat(r["updated_at"]),
        )

    def list_agents(self) -> list[AgentProfile]:
        with self._lock:
            rows = self.conn.execute(
                "SELECT * FROM agents ORDER BY is_template DESC, name ASC"
            ).fetchall()
            return [self._row_to_agent(r) for r in rows]

    def get_agent(self, agent_id: str) -> AgentProfile | None:
        with self._lock:
            r = self.conn.execute("SELECT * FROM agents WHERE id = ?", (agent_id,)).fetchone()
            return self._row_to_agent(r) if r else None

    def create_agent(self, agent: AgentProfile) -> AgentProfile:
        with self._lock, self.conn:
            self.conn.execute(
                """
                INSERT INTO agents (
                    id, name, description, role, system_prompt, model_id, runtime,
                    allowed_tools, capabilities, input_schema, output_schema, params,
                    max_retries, execution_budget_s, enabled, is_template,
                    schema_version, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    agent.id,
                    agent.name,
                    agent.description,
                    agent.role,
                    agent.system_prompt,
                    agent.model_id,
                    agent.runtime,
                    json.dumps(agent.allowed_tools),
                    json.dumps(agent.capabilities),
                    json.dumps(agent.input_schema),
                    json.dumps(agent.output_schema),
                    json.dumps(agent.params),
                    agent.max_retries,
                    agent.execution_budget_s,
                    int(agent.enabled),
                    int(agent.is_template),
                    agent.schema_version,
                    _iso(agent.created_at),
                    _iso(agent.updated_at),
                ),
            )
            return agent

    def update_agent(self, agent_id: str, updates: dict) -> AgentProfile | None:
        existing = self.get_agent(agent_id)
        if not existing:
            return None
        merged = existing.model_copy(update={k: v for k, v in updates.items() if v is not None})
        now = _now_iso()
        with self._lock, self.conn:
            self.conn.execute(
                """
                UPDATE agents
                SET name=?, description=?, role=?, system_prompt=?, model_id=?, runtime=?,
                    allowed_tools=?, capabilities=?, input_schema=?, output_schema=?, params=?,
                    max_retries=?, execution_budget_s=?, enabled=?, updated_at=?
                WHERE id=?
                """,
                (
                    merged.name,
                    merged.description,
                    merged.role,
                    merged.system_prompt,
                    merged.model_id,
                    merged.runtime,
                    json.dumps(merged.allowed_tools),
                    json.dumps(merged.capabilities),
                    json.dumps(merged.input_schema),
                    json.dumps(merged.output_schema),
                    json.dumps(merged.params),
                    merged.max_retries,
                    merged.execution_budget_s,
                    int(merged.enabled),
                    now,
                    agent_id,
                ),
            )
        return self.get_agent(agent_id)

    def delete_agent(self, agent_id: str) -> bool:
        with self._lock, self.conn:
            cur = self.conn.execute("DELETE FROM agents WHERE id = ?", (agent_id,))
            return cur.rowcount > 0

    def upsert_memory(self, entry: AgentMemoryEntry) -> AgentMemoryEntry:
        with self._lock, self.conn:
            existing = self.conn.execute(
                """
                SELECT id FROM agent_memory
                WHERE agent_id = ? AND COALESCE(project_id, '') = COALESCE(?, '') AND key = ?
                """,
                (entry.agent_id, entry.project_id, entry.key),
            ).fetchone()
            now = _now_iso()
            if existing:
                self.conn.execute(
                    "UPDATE agent_memory SET value = ?, updated_at = ? WHERE id = ?",
                    (entry.value, now, existing["id"]),
                )
                entry = entry.model_copy(update={"id": existing["id"]})
            else:
                self.conn.execute(
                    """
                    INSERT INTO agent_memory (id, agent_id, project_id, key, value, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        entry.id,
                        entry.agent_id,
                        entry.project_id,
                        entry.key,
                        entry.value,
                        _iso(entry.created_at),
                        now,
                    ),
                )
            return entry

    def list_memory(self, agent_id: str, project_id: str | None = None) -> list[AgentMemoryEntry]:
        with self._lock:
            if project_id is None:
                rows = self.conn.execute(
                    "SELECT * FROM agent_memory WHERE agent_id = ? ORDER BY updated_at DESC",
                    (agent_id,),
                ).fetchall()
            else:
                rows = self.conn.execute(
                    """
                    SELECT * FROM agent_memory
                    WHERE agent_id = ? AND (project_id = ? OR project_id IS NULL)
                    ORDER BY updated_at DESC
                    """,
                    (agent_id, project_id),
                ).fetchall()
            return [
                AgentMemoryEntry(
                    id=r["id"],
                    agent_id=r["agent_id"],
                    project_id=r["project_id"],
                    key=r["key"],
                    value=r["value"],
                    created_at=datetime.fromisoformat(r["created_at"]),
                    updated_at=datetime.fromisoformat(r["updated_at"]),
                )
                for r in rows
            ]

    def record_execution(self, log: AgentExecutionLog) -> AgentExecutionLog:
        with self._lock, self.conn:
            self.conn.execute(
                """
                INSERT INTO agent_executions (
                    id, agent_id, project_id, workflow_run_id, job_id, status,
                    input_payload, output_payload, error_message, elapsed_ms, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    log.id,
                    log.agent_id,
                    log.project_id,
                    log.workflow_run_id,
                    log.job_id,
                    log.status,
                    json.dumps(log.input_payload),
                    json.dumps(log.output_payload),
                    log.error_message,
                    log.elapsed_ms,
                    _iso(log.created_at),
                ),
            )
            return log

    def list_executions(self, agent_id: str, limit: int = 50) -> list[AgentExecutionLog]:
        with self._lock:
            rows = self.conn.execute(
                "SELECT * FROM agent_executions WHERE agent_id = ? ORDER BY created_at DESC LIMIT ?",
                (agent_id, limit),
            ).fetchall()
            return [
                AgentExecutionLog(
                    id=r["id"],
                    agent_id=r["agent_id"],
                    project_id=r["project_id"],
                    workflow_run_id=r["workflow_run_id"],
                    job_id=r["job_id"],
                    status=r["status"],
                    input_payload=json.loads(r["input_payload"]),
                    output_payload=json.loads(r["output_payload"]),
                    error_message=r["error_message"],
                    elapsed_ms=r["elapsed_ms"],
                    created_at=datetime.fromisoformat(r["created_at"]),
                )
                for r in rows
            ]
