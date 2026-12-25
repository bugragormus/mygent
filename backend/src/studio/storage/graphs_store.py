"""Persistence layer for Phase 5 Visual Workflow Studio graphs and runs."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

from studio.domain.models import new_id
from studio.workflows.graph_schema import (
    GraphNodeState,
    GraphPayload,
    GraphRunRecord,
    GraphWorkflow,
    default_graph_templates,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None


class GraphStore:
    def __init__(self, conn: sqlite3.Connection, lock) -> None:
        self.conn = conn
        self._lock = lock
        self.seed_templates()

    def seed_templates(self) -> None:
        with self._lock, self.conn:
            for wf in default_graph_templates():
                self.conn.execute(
                    """
                    INSERT INTO graph_workflows (
                        id, project_id, name, description, version, status,
                        is_template, graph_json, schema_version, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        name=excluded.name,
                        description=excluded.description,
                        version=excluded.version,
                        status=excluded.status,
                        is_template=excluded.is_template,
                        graph_json=excluded.graph_json,
                        schema_version=excluded.schema_version,
                        updated_at=excluded.updated_at
                    """,
                    (
                        wf.id,
                        wf.project_id,
                        wf.name,
                        wf.description,
                        wf.version,
                        wf.status,
                        int(wf.is_template),
                        wf.graph.model_dump_json(),
                        wf.schema_version,
                        _iso(wf.created_at),
                        _iso(wf.updated_at),
                    ),
                )

    def _row_to_wf(self, r: sqlite3.Row) -> GraphWorkflow:
        return GraphWorkflow(
            id=r["id"],
            project_id=r["project_id"],
            name=r["name"],
            description=r["description"],
            version=r["version"],
            status=r["status"],
            is_template=bool(r["is_template"]),
            graph=GraphPayload.model_validate_json(r["graph_json"]),
            schema_version=r["schema_version"],
            created_at=datetime.fromisoformat(r["created_at"]),
            updated_at=datetime.fromisoformat(r["updated_at"]),
        )

    def list_workflows(self, project_id: str | None = None) -> list[GraphWorkflow]:
        with self._lock:
            if project_id:
                rows = self.conn.execute(
                    "SELECT * FROM graph_workflows WHERE project_id = ? OR is_template = 1 ORDER BY is_template DESC, updated_at DESC",
                    (project_id,),
                ).fetchall()
            else:
                rows = self.conn.execute(
                    "SELECT * FROM graph_workflows ORDER BY is_template DESC, updated_at DESC"
                ).fetchall()
            return [self._row_to_wf(r) for r in rows]

    def get_workflow(self, graph_id: str) -> GraphWorkflow | None:
        with self._lock:
            r = self.conn.execute("SELECT * FROM graph_workflows WHERE id = ?", (graph_id,)).fetchone()
            return self._row_to_wf(r) if r else None

    def create_workflow(self, wf: GraphWorkflow) -> GraphWorkflow:
        with self._lock, self.conn:
            self.conn.execute(
                """
                INSERT INTO graph_workflows (
                    id, project_id, name, description, version, status,
                    is_template, graph_json, schema_version, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    wf.id,
                    wf.project_id,
                    wf.name,
                    wf.description,
                    wf.version,
                    wf.status,
                    int(wf.is_template),
                    wf.graph.model_dump_json(),
                    wf.schema_version,
                    _iso(wf.created_at),
                    _iso(wf.updated_at),
                ),
            )
            return wf

    def update_workflow(
        self,
        graph_id: str,
        *,
        name: str | None = None,
        description: str | None = None,
        graph: GraphPayload | None = None,
        project_id: str | None = None,
    ) -> GraphWorkflow | None:
        existing = self.get_workflow(graph_id)
        if not existing:
            return None
        if existing.status == "published":
            raise ValueError("Published workflow versions are immutable; duplicate or create a new version.")
        new_name = name if name is not None else existing.name
        new_desc = description if description is not None else existing.description
        new_graph = graph if graph is not None else existing.graph
        new_proj = project_id if project_id is not None else existing.project_id
        with self._lock, self.conn:
            self.conn.execute(
                """
                UPDATE graph_workflows
                SET name=?, description=?, project_id=?, graph_json=?, updated_at=?
                WHERE id=?
                """,
                (new_name, new_desc, new_proj, new_graph.model_dump_json(), _now_iso(), graph_id),
            )
        return self.get_workflow(graph_id)

    def publish_workflow(self, graph_id: str) -> GraphWorkflow | None:
        existing = self.get_workflow(graph_id)
        if not existing:
            return None
        with self._lock, self.conn:
            self.conn.execute(
                "UPDATE graph_workflows SET status='published', updated_at=? WHERE id=?",
                (_now_iso(), graph_id),
            )
        return self.get_workflow(graph_id)

    def duplicate_workflow(self, graph_id: str, *, new_name: str | None = None) -> GraphWorkflow | None:
        existing = self.get_workflow(graph_id)
        if not existing:
            return None
        clone = GraphWorkflow(
            id=new_id(),
            project_id=existing.project_id,
            name=new_name or f"{existing.name} (Copy)",
            description=existing.description,
            version=existing.version + 1 if existing.status == "published" else 1,
            status="draft",
            is_template=False,
            graph=existing.graph.model_copy(deep=True),
        )
        return self.create_workflow(clone)

    def delete_workflow(self, graph_id: str) -> bool:
        with self._lock, self.conn:
            cur = self.conn.execute(
                "DELETE FROM graph_workflows WHERE id = ? AND is_template = 0",
                (graph_id,),
            )
            return cur.rowcount > 0

    def _row_to_run(self, r: sqlite3.Row) -> GraphRunRecord:
        raw_states = json.loads(r["node_states_json"])
        states = {k: GraphNodeState.model_validate(v) for k, v in raw_states.items()}
        return GraphRunRecord(
            id=r["id"],
            graph_id=r["graph_id"],
            graph_version=r["graph_version"],
            status=r["status"],
            node_states=states,
            outputs=json.loads(r["outputs_json"]),
            error_message=r["error_message"],
            started_at=datetime.fromisoformat(r["started_at"]),
            finished_at=datetime.fromisoformat(r["finished_at"]) if r["finished_at"] else None,
            created_at=datetime.fromisoformat(r["created_at"]),
        )

    def create_run(self, run: GraphRunRecord) -> GraphRunRecord:
        with self._lock, self.conn:
            self.conn.execute(
                """
                INSERT INTO graph_runs (
                    id, graph_id, graph_version, status, node_states_json,
                    outputs_json, error_message, started_at, finished_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run.id,
                    run.graph_id,
                    run.graph_version,
                    run.status,
                    json.dumps({k: v.model_dump(mode="json") for k, v in run.node_states.items()}),
                    json.dumps(run.outputs),
                    run.error_message,
                    _iso(run.started_at),
                    _iso(run.finished_at),
                    _iso(run.created_at),
                ),
            )
            return run

    def update_run(self, run: GraphRunRecord) -> GraphRunRecord:
        with self._lock, self.conn:
            row = self.conn.execute("SELECT status FROM graph_runs WHERE id = ?", (run.id,)).fetchone()
            if row and row["status"] == "cancelled" and run.status != "cancelled":
                return self.get_run(run.id) or run
            self.conn.execute(
                """
                UPDATE graph_runs
                SET status=?, node_states_json=?, outputs_json=?, error_message=?, finished_at=?
                WHERE id=?
                """,
                (
                    run.status,
                    json.dumps({k: v.model_dump(mode="json") for k, v in run.node_states.items()}),
                    json.dumps(run.outputs),
                    run.error_message,
                    _iso(run.finished_at),
                    run.id,
                ),
            )
            return self.get_run(run.id) or run

    def get_run(self, run_id: str) -> GraphRunRecord | None:
        with self._lock:
            r = self.conn.execute("SELECT * FROM graph_runs WHERE id = ?", (run_id,)).fetchone()
            return self._row_to_run(r) if r else None

    def list_runs(self, graph_id: str | None = None, limit: int = 50) -> list[GraphRunRecord]:
        with self._lock:
            if graph_id:
                rows = self.conn.execute(
                    "SELECT * FROM graph_runs WHERE graph_id = ? ORDER BY created_at DESC LIMIT ?",
                    (graph_id, limit),
                ).fetchall()
            else:
                rows = self.conn.execute(
                    "SELECT * FROM graph_runs ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            return [self._row_to_run(r) for r in rows]

    def recover_interrupted_runs(self) -> int:
        with self._lock, self.conn:
            cur = self.conn.execute(
                "UPDATE graph_runs SET status='interrupted', finished_at=? WHERE status='running'",
                (_now_iso(),),
            )
            return cur.rowcount
