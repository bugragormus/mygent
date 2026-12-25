"""Project CRUD, assignments, and versioned workflow definition persistence."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

from studio.domain.models import Project
from studio.workflows.schema import WorkflowDefinition, WorkflowStepSpec, default_workflow_definition


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _iso(dt: datetime) -> str:
    return dt.isoformat()


class ProjectStore:
    def __init__(self, conn: sqlite3.Connection, lock) -> None:
        self.conn = conn
        self._lock = lock
        self.seed_default_workflow()

    def seed_default_workflow(self) -> None:
        wf = default_workflow_definition()
        with self._lock, self.conn:
            self.conn.execute(
                """
                INSERT OR IGNORE INTO workflow_definitions (
                    id, name, version, description, entry_step_id, steps,
                    schema_version, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    wf.id,
                    wf.name,
                    wf.version,
                    wf.description,
                    wf.entry_step_id,
                    json.dumps([s.model_dump() for s in wf.steps]),
                    wf.schema_version,
                    _iso(wf.created_at),
                    _iso(wf.updated_at),
                ),
            )

    def _row_to_project(self, r: sqlite3.Row) -> Project:
        return Project(
            id=r["id"],
            name=r["name"],
            description=r["description"],
            schema_version=r["schema_version"],
            created_at=datetime.fromisoformat(r["created_at"]),
            updated_at=datetime.fromisoformat(r["updated_at"]),
        )

    def list_projects(self) -> list[Project]:
        with self._lock:
            rows = self.conn.execute("SELECT * FROM projects ORDER BY updated_at DESC").fetchall()
            return [self._row_to_project(r) for r in rows]

    def get_project(self, project_id: str) -> Project | None:
        with self._lock:
            r = self.conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
            return self._row_to_project(r) if r else None

    def create_project(self, project: Project) -> Project:
        with self._lock, self.conn:
            self.conn.execute(
                """
                INSERT INTO projects (id, name, description, schema_version, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    project.id,
                    project.name,
                    project.description,
                    project.schema_version,
                    _iso(project.created_at),
                    _iso(project.updated_at),
                ),
            )
            return project

    def update_project(self, project_id: str, *, name: str | None = None, description: str | None = None) -> Project | None:
        existing = self.get_project(project_id)
        if not existing:
            return None
        new_name = name if name is not None else existing.name
        new_desc = description if description is not None else existing.description
        with self._lock, self.conn:
            self.conn.execute(
                "UPDATE projects SET name=?, description=?, updated_at=? WHERE id=?",
                (new_name, new_desc, _now_iso(), project_id),
            )
        return self.get_project(project_id)

    def delete_project(self, project_id: str) -> bool:
        with self._lock, self.conn:
            cur = self.conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
            return cur.rowcount > 0

    def assign(self, project_id: str, kind: str, target_id: str) -> None:
        with self._lock, self.conn:
            self.conn.execute(
                """
                INSERT OR IGNORE INTO project_assignments (project_id, kind, target_id, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (project_id, kind, target_id, _now_iso()),
            )

    def list_assignments(self, project_id: str) -> dict[str, list[str]]:
        with self._lock:
            rows = self.conn.execute(
                "SELECT kind, target_id FROM project_assignments WHERE project_id = ?",
                (project_id,),
            ).fetchall()
            out: dict[str, list[str]] = {"characters": [], "agents": []}
            for r in rows:
                out.setdefault(r["kind"], []).append(r["target_id"])
            return out

    def _row_to_wf_def(self, r: sqlite3.Row) -> WorkflowDefinition:
        steps = [WorkflowStepSpec.model_validate(s) for s in json.loads(r["steps"])]
        return WorkflowDefinition(
            id=r["id"],
            name=r["name"],
            version=r["version"],
            description=r["description"],
            entry_step_id=r["entry_step_id"],
            steps=steps,
            schema_version=r["schema_version"],
            created_at=datetime.fromisoformat(r["created_at"]),
            updated_at=datetime.fromisoformat(r["updated_at"]),
        )

    def list_workflow_definitions(self) -> list[WorkflowDefinition]:
        with self._lock:
            rows = self.conn.execute("SELECT * FROM workflow_definitions ORDER BY name ASC").fetchall()
            return [self._row_to_wf_def(r) for r in rows]

    def create_workflow_definition(self, wf: WorkflowDefinition) -> WorkflowDefinition:
        with self._lock, self.conn:
            self.conn.execute(
                """
                INSERT INTO workflow_definitions (
                    id, name, version, description, entry_step_id, steps,
                    schema_version, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    wf.id,
                    wf.name,
                    wf.version,
                    wf.description,
                    wf.entry_step_id,
                    json.dumps([s.model_dump() for s in wf.steps]),
                    wf.schema_version,
                    _iso(wf.created_at),
                    _iso(wf.updated_at),
                ),
            )
            return wf

    def delete_workflow_definition(self, wf_id: str) -> bool:
        with self._lock, self.conn:
            cur = self.conn.execute("DELETE FROM workflow_definitions WHERE id = ?", (wf_id,))
            return cur.rowcount > 0
