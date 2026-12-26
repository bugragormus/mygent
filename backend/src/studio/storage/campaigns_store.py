"""SQLite persistence for persistent Campaign Orchestrator (Phase 9 — migration v11)."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _row_to_item(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "campaign_id": row["campaign_id"],
        "scene_index": int(row["scene_index"]),
        "kind": row["kind"],
        "asset_id": row["asset_id"],
        "prompt": row["prompt"],
        "qa_status": row["qa_status"],
        "qa_summary": row["qa_summary"],
        "approved": bool(row["approved"]),
        "commercial_allowed": bool(row["commercial_allowed"]),
        "metadata": json.loads(row["metadata_json"] or "{}"),
        "created_at": row["created_at"],
    }


def _row_to_campaign(row: sqlite3.Row, items: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return {
        "id": row["id"],
        "project_id": row["project_id"],
        "template_id": row["template_id"],
        "name": row["name"],
        "brief": row["brief"],
        "language": row["language"],
        "aspect": row["aspect"],
        "scene_count": int(row["scene_count"]),
        "character_id": row["character_id"],
        "product_id": row["product_id"],
        "voice_profile_id": row["voice_profile_id"],
        "status": row["status"],
        "current_stage": row["current_stage"],
        "storyboard": json.loads(row["storyboard_json"] or "[]"),
        "ad_copy": row["ad_copy"],
        "narration_script": row["narration_script"],
        "video_project_id": row["video_project_id"],
        "video_render_id": row["video_render_id"],
        "audio_asset_id": row["audio_asset_id"],
        "subtitles": json.loads(row["subtitles_json"] or "[]"),
        "approval_state": json.loads(row["approval_state_json"] or "{}"),
        "package_path": row["package_path"],
        "package_sha256": row["package_sha256"],
        "error_message": row["error_message"],
        "reference_snapshot": json.loads(row["reference_snapshot_json"] or "{}") if "reference_snapshot_json" in row.keys() else {},
        "cancel_requested": bool(row["cancel_requested"]) if "cancel_requested" in row.keys() else False,
        "schema_version": int(row["schema_version"]),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "items": items if items is not None else [],
    }


class CampaignStore:
    def __init__(self, conn: sqlite3.Connection, lock: threading.RLock) -> None:
        self._conn = conn
        self._lock = lock

    def list_items(self, campaign_id: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM campaign_items WHERE campaign_id=? ORDER BY scene_index ASC, created_at ASC",
                (campaign_id,),
            ).fetchall()
            return [_row_to_item(r) for r in rows]

    def list_campaigns(self, *, project_id: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            if project_id:
                rows = self._conn.execute(
                    "SELECT * FROM campaigns WHERE project_id=? ORDER BY updated_at DESC",
                    (project_id,),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT * FROM campaigns ORDER BY updated_at DESC"
                ).fetchall()
            return [_row_to_campaign(r, self.list_items(r["id"])) for r in rows]

    def get_campaign(self, campaign_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM campaigns WHERE id=?",
                (campaign_id,),
            ).fetchone()
            if not row:
                return None
            return _row_to_campaign(row, self.list_items(campaign_id))

    def create_campaign(
        self,
        *,
        name: str,
        brief: str,
        language: str = "tr",
        aspect: str = "9:16",
        scene_count: int = 3,
        template_id: str = "tpl-unified-media-campaign",
        project_id: str | None = None,
        character_id: str | None = None,
        product_id: str | None = None,
        voice_profile_id: str | None = None,
    ) -> dict[str, Any]:
        cid = str(uuid4())
        now = _now_iso()
        with self._lock, self._conn:
            self._conn.execute(
                """
                INSERT INTO campaigns (
                    id, project_id, template_id, name, brief, language, aspect,
                    scene_count, character_id, product_id, voice_profile_id,
                    status, current_stage, storyboard_json, ad_copy, narration_script,
                    subtitles_json, approval_state_json, schema_version, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'draft', 'brief', '[]', '', '', '[]', '{}', 1, ?, ?)
                """,
                (
                    cid,
                    project_id,
                    template_id,
                    name.strip(),
                    brief.strip(),
                    language,
                    aspect,
                    max(1, min(8, int(scene_count))),
                    character_id,
                    product_id,
                    voice_profile_id,
                    now,
                    now,
                ),
            )
        out = self.get_campaign(cid)
        assert out is not None
        return out

    def update_campaign(self, campaign_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        cur = self.get_campaign(campaign_id)
        if not cur:
            return None
        json_cols = {
            "storyboard": "storyboard_json",
            "subtitles": "subtitles_json",
            "approval_state": "approval_state_json",
            "reference_snapshot": "reference_snapshot_json",
        }
        plain_cols = {
            "project_id",
            "template_id",
            "name",
            "brief",
            "language",
            "aspect",
            "scene_count",
            "character_id",
            "product_id",
            "voice_profile_id",
            "status",
            "current_stage",
            "ad_copy",
            "narration_script",
            "video_project_id",
            "video_render_id",
            "audio_asset_id",
            "package_path",
            "package_sha256",
            "error_message",
            "cancel_requested",
        }
        sets: list[str] = ["updated_at=?"]
        vals: list[Any] = [_now_iso()]
        for k, v in updates.items():
            if k in json_cols:
                sets.append(f"{json_cols[k]}=?")
                vals.append(json.dumps(v))
            elif k in plain_cols:
                sets.append(f"{k}=?")
                vals.append(v)
        vals.append(campaign_id)
        with self._lock, self._conn:
            self._conn.execute(
                f"UPDATE campaigns SET {', '.join(sets)} WHERE id=?",
                tuple(vals),
            )
        return self.get_campaign(campaign_id)

    def add_item(
        self,
        campaign_id: str,
        *,
        kind: str,
        scene_index: int = 0,
        asset_id: str | None = None,
        prompt: str = "",
        qa_status: str = "pending",
        qa_summary: str = "",
        approved: bool = False,
        commercial_allowed: bool = False,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        iid = str(uuid4())
        now = _now_iso()
        with self._lock, self._conn:
            self._conn.execute(
                """
                INSERT INTO campaign_items (
                    id, campaign_id, scene_index, kind, asset_id, prompt,
                    qa_status, qa_summary, approved, commercial_allowed,
                    metadata_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    iid,
                    campaign_id,
                    scene_index,
                    kind,
                    asset_id,
                    prompt,
                    qa_status,
                    qa_summary,
                    1 if approved else 0,
                    1 if commercial_allowed else 0,
                    json.dumps(metadata or {}),
                    now,
                ),
            )
        with self._lock:
            row = self._conn.execute("SELECT * FROM campaign_items WHERE id=?", (iid,)).fetchone()
            assert row is not None
            return _row_to_item(row)

    def update_item(self, item_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        sets: list[str] = []
        vals: list[Any] = []
        for k in ("asset_id", "prompt", "qa_status", "qa_summary"):
            if k in updates:
                sets.append(f"{k}=?")
                vals.append(updates[k])
        for k in ("approved", "commercial_allowed"):
            if k in updates:
                sets.append(f"{k}=?")
                vals.append(1 if updates[k] else 0)
        if "metadata" in updates:
            sets.append("metadata_json=?")
            vals.append(json.dumps(updates["metadata"]))
        if not sets:
            return None
        vals.append(item_id)
        with self._lock, self._conn:
            self._conn.execute(
                f"UPDATE campaign_items SET {', '.join(sets)} WHERE id=?",
                tuple(vals),
            )
        with self._lock:
            row = self._conn.execute("SELECT * FROM campaign_items WHERE id=?", (item_id,)).fetchone()
            return _row_to_item(row) if row else None

    def clear_items_of_kind(self, campaign_id: str, kind: str) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "DELETE FROM campaign_items WHERE campaign_id=? AND kind=?",
                (campaign_id, kind),
            )

    def duplicate_campaign(self, campaign_id: str) -> dict[str, Any] | None:
        cur = self.get_campaign(campaign_id)
        if not cur:
            return None
        return self.create_campaign(
            name=f"{cur['name']} (Copy)",
            brief=cur["brief"],
            language=cur["language"],
            aspect=cur["aspect"],
            scene_count=cur["scene_count"],
            template_id=cur["template_id"],
            project_id=cur["project_id"],
            character_id=cur["character_id"],
            product_id=cur["product_id"],
            voice_profile_id=cur["voice_profile_id"],
        )

    def delete_campaign(self, campaign_id: str) -> bool:
        with self._lock, self._conn:
            res = self._conn.execute("DELETE FROM campaigns WHERE id=?", (campaign_id,))
            return res.rowcount > 0
