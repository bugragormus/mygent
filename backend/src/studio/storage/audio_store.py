"""SQLite store for versioned voice profiles and audio assets with full provenance."""

from __future__ import annotations

import json
import sqlite3
import threading
from typing import Any

from studio.domain.models import new_id, utc_now


class AudioStore:
    def __init__(self, conn: sqlite3.Connection, lock: threading.RLock) -> None:
        self.conn = conn
        self._lock = lock

    def seed_default_profiles(self) -> None:
        existing = self.list_voice_profiles(include_archived=True)
        if existing:
            return
        defaults = [
            {
                "id": "voice-kokoro-heart-en",
                "name": "Kokoro Heart (EN)",
                "description": "Warm American English narrator preset (Apache-2.0)",
                "model_id": "kokoro-82m-bf16",
                "model_revision": "a71e4d38b236d968966a2002c4c895dbd12b1c3c",
                "language": "en",
                "voice_type": "preset",
                "preset_voice": "af_heart",
                "style_params": {"speed": 1.0},
                "consent_confirmed": True,
                "consent_note": "Built-in synthetic Kokoro-82M preset (Apache-2.0)",
                "commercial_allowed": True,
            },
            {
                "id": "voice-kokoro-adam-en",
                "name": "Kokoro Adam (EN)",
                "description": "Clear male American English voiceover preset (Apache-2.0)",
                "model_id": "kokoro-82m-bf16",
                "model_revision": "a71e4d38b236d968966a2002c4c895dbd12b1c3c",
                "language": "en",
                "voice_type": "preset",
                "preset_voice": "am_adam",
                "style_params": {"speed": 1.0},
                "consent_confirmed": True,
                "consent_note": "Built-in synthetic Kokoro-82M preset (Apache-2.0)",
                "commercial_allowed": True,
            },
            {
                "id": "voice-chatterbox-default-tr",
                "name": "Chatterbox Default (TR)",
                "description": "Expressive Turkish narration using default model conditioning (MIT)",
                "model_id": "chatterbox-mtl-v3",
                "model_revision": "5bb1f6ee58e50c3b8d408bc82a6d3740c2db6e18",
                "language": "tr",
                "voice_type": "preset",
                "preset_voice": None,
                "style_params": {"exaggeration": 0.3, "cfg_weight": 0.5, "temperature": 0.8},
                "consent_confirmed": True,
                "consent_note": "Built-in Chatterbox Multilingual V3 default conditioning (MIT)",
                "commercial_allowed": True,
            },
            {
                "id": "voice-chatterbox-default-en",
                "name": "Chatterbox Default (EN)",
                "description": "Expressive English narration using default model conditioning (MIT)",
                "model_id": "chatterbox-mtl-v3",
                "model_revision": "5bb1f6ee58e50c3b8d408bc82a6d3740c2db6e18",
                "language": "en",
                "voice_type": "preset",
                "preset_voice": None,
                "style_params": {"exaggeration": 0.3, "cfg_weight": 0.5, "temperature": 0.8},
                "consent_confirmed": True,
                "consent_note": "Built-in Chatterbox Multilingual V3 default conditioning (MIT)",
                "commercial_allowed": True,
            },
        ]
        for d in defaults:
            self.create_voice_profile(d)

    def _row_to_profile(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "name": row["name"],
            "description": row["description"],
            "model_id": row["model_id"],
            "model_revision": row["model_revision"],
            "language": row["language"],
            "voice_type": row["voice_type"],
            "preset_voice": row["preset_voice"],
            "reference_audio_path": row["reference_audio_path"],
            "reference_transcript": row["reference_transcript"],
            "style_params": json.loads(row["style_params_json"] or "{}"),
            "preview_audio_asset_id": row["preview_audio_asset_id"],
            "project_id": row["project_id"],
            "character_id": row["character_id"],
            "consent_confirmed": bool(row["consent_confirmed"]),
            "consent_note": row["consent_note"],
            "commercial_allowed": bool(row["commercial_allowed"]),
            "archived": bool(row["archived"]),
            "version": int(row["version"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def create_voice_profile(self, data: dict[str, Any]) -> dict[str, Any]:
        pid = data.get("id") or new_id()
        now = utc_now().isoformat()
        with self._lock, self.conn:
            self.conn.execute(
                """
                INSERT INTO voice_profiles (
                    id, name, description, model_id, model_revision, language, voice_type,
                    preset_voice, reference_audio_path, reference_transcript, style_params_json,
                    preview_audio_asset_id, project_id, character_id, consent_confirmed,
                    consent_note, commercial_allowed, archived, version, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 1, ?, ?)
                """,
                (
                    pid,
                    data["name"],
                    data.get("description", ""),
                    data["model_id"],
                    data["model_revision"],
                    data.get("language", "en"),
                    data.get("voice_type", "preset"),
                    data.get("preset_voice"),
                    data.get("reference_audio_path"),
                    data.get("reference_transcript"),
                    json.dumps(data.get("style_params") or {}),
                    data.get("preview_audio_asset_id"),
                    data.get("project_id"),
                    data.get("character_id"),
                    1 if data.get("consent_confirmed") else 0,
                    data.get("consent_note", ""),
                    1 if data.get("commercial_allowed", True) else 0,
                    now,
                    now,
                ),
            )
            prof = self.get_voice_profile(pid)
            assert prof is not None
            self.conn.execute(
                "INSERT INTO voice_profile_versions (id, profile_id, version, snapshot_json, change_note, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (new_id(), pid, 1, json.dumps(prof), "initial version", now),
            )
        return prof

    def get_voice_profile(self, profile_id: str) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT * FROM voice_profiles WHERE id = ?", (profile_id,)).fetchone()
        return self._row_to_profile(row) if row else None

    def list_voice_profiles(self, *, include_archived: bool = False) -> list[dict[str, Any]]:
        sql = "SELECT * FROM voice_profiles"
        if not include_archived:
            sql += " WHERE archived = 0"
        sql += " ORDER BY created_at ASC"
        return [self._row_to_profile(r) for r in self.conn.execute(sql).fetchall()]

    def list_voice_versions(self, profile_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM voice_profile_versions WHERE profile_id = ? ORDER BY version DESC",
            (profile_id,),
        ).fetchall()
        return [
            {
                "id": r["id"],
                "profile_id": r["profile_id"],
                "version": int(r["version"]),
                "snapshot": json.loads(r["snapshot_json"]),
                "change_note": r["change_note"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def update_voice_profile(self, profile_id: str, patch: dict[str, Any], change_note: str = "updated") -> dict[str, Any] | None:
        cur = self.get_voice_profile(profile_id)
        if not cur:
            return None
        next_ver = cur["version"] + 1
        now = utc_now().isoformat()
        with self._lock, self.conn:
            self.conn.execute(
                """
                UPDATE voice_profiles
                SET name=?, description=?, language=?, preset_voice=?, style_params_json=?,
                    project_id=?, character_id=?, archived=?, version=?, updated_at=?
                WHERE id=?
                """,
                (
                    patch.get("name", cur["name"]),
                    patch.get("description", cur["description"]),
                    patch.get("language", cur["language"]),
                    patch.get("preset_voice", cur["preset_voice"]),
                    json.dumps(patch.get("style_params", cur["style_params"])),
                    patch.get("project_id", cur["project_id"]),
                    patch.get("character_id", cur["character_id"]),
                    1 if patch.get("archived", cur["archived"]) else 0,
                    next_ver,
                    now,
                    profile_id,
                ),
            )
            updated = self.get_voice_profile(profile_id)
            assert updated is not None
            self.conn.execute(
                "INSERT INTO voice_profile_versions (id, profile_id, version, snapshot_json, change_note, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (new_id(), profile_id, next_ver, json.dumps(updated), change_note, now),
            )
        return updated

    def count_profile_dependencies(self, profile_id: str) -> dict[str, int]:
        assets_cnt = int(
            self.conn.execute(
                "SELECT COUNT(*) AS c FROM audio_assets WHERE voice_profile_id = ?",
                (profile_id,),
            ).fetchone()["c"]
        )
        return {"audio_assets": assets_cnt}

    def get_character_voice(self, character_id: str, *, language: str | None = None) -> dict[str, Any] | None:
        if language:
            row = self.conn.execute(
                "SELECT * FROM voice_profiles WHERE character_id = ? AND language = ? AND archived = 0 ORDER BY version DESC, updated_at DESC LIMIT 1",
                (character_id, language),
            ).fetchone()
            if row:
                return self._row_to_profile(row)
        row = self.conn.execute(
            "SELECT * FROM voice_profiles WHERE character_id = ? AND archived = 0 ORDER BY version DESC, updated_at DESC LIMIT 1",
            (character_id,),
        ).fetchone()
        return self._row_to_profile(row) if row else None

    def delete_voice_profile(self, profile_id: str) -> bool:
        deps = self.count_profile_dependencies(profile_id)
        if deps["audio_assets"] > 0:
            raise ValueError(
                f"Voice profile '{profile_id}' is referenced by {deps['audio_assets']} audio asset(s); archive it instead."
            )
        with self._lock, self.conn:
            cur = self.conn.execute("DELETE FROM voice_profiles WHERE id = ?", (profile_id,))
            return cur.rowcount > 0

    def _row_to_audio(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "project_id": row["project_id"],
            "character_id": row["character_id"],
            "voice_profile_id": row["voice_profile_id"],
            "voice_profile_version": row["voice_profile_version"],
            "parent_ids": json.loads(row["parent_ids_json"] or "[]"),
            "relative_path": row["relative_path"],
            "sha256": row["sha256"],
            "byte_size": int(row["byte_size"]),
            "duration_s": float(row["duration_s"]),
            "sample_rate": int(row["sample_rate"]),
            "channels": int(row["channels"]),
            "format": row["format"],
            "script_text": row["script_text"],
            "normalized_text": row["normalized_text"],
            "language": row["language"],
            "model_id": row["model_id"],
            "model_revision": row["model_revision"],
            "params": json.loads(row["params_json"] or "{}"),
            "inference_s": float(row["inference_s"]),
            "rtf": float(row["rtf"]),
            "synthetic_label": bool(row["synthetic_label"]),
            "commercial_status": row["commercial_status"],
            "approved": bool(row["approved"]),
            "workflow_run_id": row["workflow_run_id"],
            "created_at": row["created_at"],
        }

    def create_audio_asset(self, data: dict[str, Any]) -> dict[str, Any]:
        aid = data.get("id") or new_id()
        now = utc_now().isoformat()
        with self._lock, self.conn:
            self.conn.execute(
                """
                INSERT INTO audio_assets (
                    id, project_id, character_id, voice_profile_id, voice_profile_version,
                    parent_ids_json, relative_path, sha256, byte_size, duration_s,
                    sample_rate, channels, format, script_text, normalized_text,
                    language, model_id, model_revision, params_json, inference_s, rtf,
                    synthetic_label, commercial_status, approved, workflow_run_id, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    aid,
                    data.get("project_id"),
                    data.get("character_id"),
                    data.get("voice_profile_id"),
                    data.get("voice_profile_version"),
                    json.dumps(data.get("parent_ids") or []),
                    data["relative_path"],
                    data["sha256"],
                    int(data["byte_size"]),
                    float(data["duration_s"]),
                    int(data["sample_rate"]),
                    int(data.get("channels", 1)),
                    data.get("format", "wav"),
                    data["script_text"],
                    data.get("normalized_text"),
                    data["language"],
                    data["model_id"],
                    data["model_revision"],
                    json.dumps(data.get("params") or {}),
                    float(data.get("inference_s", 0.0)),
                    float(data.get("rtf", 0.0)),
                    1 if data.get("synthetic_label", True) else 0,
                    data.get("commercial_status", "allowed"),
                    1 if data.get("approved", False) else 0,
                    data.get("workflow_run_id"),
                    now,
                ),
            )
            row = self.conn.execute("SELECT * FROM audio_assets WHERE id = ?", (aid,)).fetchone()
            assert row is not None
            return self._row_to_audio(row)

    def get_audio_asset(self, asset_id: str) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT * FROM audio_assets WHERE id = ?", (asset_id,)).fetchone()
        return self._row_to_audio(row) if row else None

    def list_audio_assets(self, *, project_id: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        if project_id:
            rows = self.conn.execute(
                "SELECT * FROM audio_assets WHERE project_id = ? ORDER BY created_at DESC LIMIT ?",
                (project_id, max(1, min(limit, 500))),
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM audio_assets ORDER BY created_at DESC LIMIT ?",
                (max(1, min(limit, 500)),),
            ).fetchall()
        return [self._row_to_audio(r) for r in rows]

    def approve_audio_asset(self, asset_id: str, approved: bool = True) -> dict[str, Any] | None:
        with self._lock, self.conn:
            cur = self.conn.execute(
                "UPDATE audio_assets SET approved = ? WHERE id = ?",
                (1 if approved else 0, asset_id),
            )
            if cur.rowcount == 0:
                return None
        return self.get_audio_asset(asset_id)

    def delete_audio_asset(self, asset_id: str) -> bool:
        with self._lock, self.conn:
            cur = self.conn.execute("DELETE FROM audio_assets WHERE id = ?", (asset_id,))
            return cur.rowcount > 0
