"""SQLite persistence for Phase 6.5B deterministic video projects & render history."""

from __future__ import annotations

import json
import sqlite3
import threading
from typing import Any

from studio.domain.models import new_id, utc_now


class VideoStore:
    def __init__(self, conn: sqlite3.Connection, lock: threading.RLock) -> None:
        self.conn = conn
        self._lock = lock

    def _row_to_project(self, r: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": r["id"],
            "name": r["name"],
            "project_id": r["project_id"],
            "character_id": r["character_id"],
            "aspect": r["aspect"],
            "quality": r["quality"],
            "fps": int(r["fps"]),
            "scenes": json.loads(r["scenes_json"] or "[]"),
            "voiceover_asset_id": r["voiceover_asset_id"],
            "bgm_path": r["bgm_path"],
            "subtitles": json.loads(r["subtitles_json"] or "[]"),
            "version": int(r["version"]),
            "commercial_allowed": bool(r["commercial_allowed"]),
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
        }

    def create_project(self, data: dict[str, Any]) -> dict[str, Any]:
        pid = data.get("id") or new_id()
        now = utc_now().isoformat()
        with self._lock, self.conn:
            self.conn.execute(
                """
                INSERT INTO video_projects (
                    id, name, project_id, character_id, aspect, quality, fps,
                    scenes_json, voiceover_asset_id, bgm_path, subtitles_json,
                    version, commercial_allowed, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)
                """,
                (
                    pid,
                    data["name"],
                    data.get("project_id"),
                    data.get("character_id"),
                    data.get("aspect", "9:16"),
                    data.get("quality", "1080p"),
                    int(data.get("fps", 30)),
                    json.dumps(data.get("scenes") or []),
                    data.get("voiceover_asset_id"),
                    data.get("bgm_path"),
                    json.dumps(data.get("subtitles") or []),
                    1 if data.get("commercial_allowed", True) else 0,
                    now,
                    now,
                ),
            )
            return self.get_project(pid)  # type: ignore[return-value]

    def get_project(self, video_project_id: str) -> dict[str, Any] | None:
        r = self.conn.execute("SELECT * FROM video_projects WHERE id = ?", (video_project_id,)).fetchone()
        return self._row_to_project(r) if r else None

    def list_projects(self) -> list[dict[str, Any]]:
        rows = self.conn.execute("SELECT * FROM video_projects ORDER BY updated_at DESC").fetchall()
        return [self._row_to_project(r) for r in rows]

    def record_render(self, data: dict[str, Any]) -> dict[str, Any]:
        rid = data.get("id") or new_id()
        now = utc_now().isoformat()
        with self._lock, self.conn:
            self.conn.execute(
                """
                INSERT INTO video_renders (
                    id, video_project_id, relative_path, sha256, byte_size,
                    width, height, duration_s, fps, video_codec, audio_codec,
                    render_s, commercial_allowed, approved, metadata_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
                """,
                (
                    rid,
                    data["video_project_id"],
                    data["relative_path"],
                    data["sha256"],
                    int(data["byte_size"]),
                    int(data["width"]),
                    int(data["height"]),
                    float(data["duration_s"]),
                    float(data["fps"]),
                    data["video_codec"],
                    data.get("audio_codec"),
                    float(data["render_s"]),
                    1 if data.get("commercial_allowed", False) else 0,
                    json.dumps(data.get("metadata") or {}),
                    now,
                ),
            )
        r = self.conn.execute("SELECT * FROM video_renders WHERE id = ?", (rid,)).fetchone()
        assert r is not None
        out = dict(r)
        out["commercial_allowed"] = bool(out["commercial_allowed"])
        out["approved"] = bool(out["approved"])
        out["metadata"] = json.loads(out.pop("metadata_json") or "{}")
        return out

    def get_render(self, render_id: str) -> dict[str, Any] | None:
        r = self.conn.execute("SELECT * FROM video_renders WHERE id = ?", (render_id,)).fetchone()
        if not r:
            return None
        d = dict(r)
        d["commercial_allowed"] = bool(d["commercial_allowed"])
        d["approved"] = bool(d["approved"])
        d["metadata"] = json.loads(d.pop("metadata_json") or "{}")
        return d

    def list_renders(self, video_project_id: str | None = None) -> list[dict[str, Any]]:
        if video_project_id:
            rows = self.conn.execute(
                "SELECT * FROM video_renders WHERE video_project_id = ? ORDER BY created_at DESC",
                (video_project_id,),
            ).fetchall()
        else:
            rows = self.conn.execute("SELECT * FROM video_renders ORDER BY created_at DESC").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["commercial_allowed"] = bool(d["commercial_allowed"])
            d["approved"] = bool(d["approved"])
            d["metadata"] = json.loads(d.pop("metadata_json") or "{}")
            out.append(d)
        return out
