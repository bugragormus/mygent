"""SQLite store for Priority B (LoRA Registry) & Priority C (Dataset Studio)."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import struct
import threading
from pathlib import Path
from typing import Any

from studio.domain.models import new_id, utc_now
from studio.storage.safetensors_validator import (
    SafetensorsValidationError,
    validate_safetensors_lora,
)

_ALLOWED_ADAPTER_EXTS = {".safetensors"}
_ALLOWED_SPLITS = {"train", "validation", "held_out_eval"}
_MAX_IMAGE_DIM = 8192


def _read_image_dimensions(path: Path) -> tuple[int, int]:
    """Zero-dependency PNG/JPEG header dimension reader. Rejects non-image or corrupt files."""
    if path.is_symlink():
        raise ValueError(f"Symlink image paths are rejected: {path.name}")
    data = path.read_bytes()
    if len(data) < 24:
        raise ValueError(f"Image file too small or corrupt: {path.name}")
    if data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
        w, h = struct.unpack(">II", data[16:24])
    elif data[:2] == b"\xff\xd8":
        i = 2
        w = h = 0
        while i + 9 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker in (0xC0, 0xC1, 0xC2):
                h, w = struct.unpack(">HH", data[i + 5 : i + 9])
                break
            if marker in (0xD8, 0xD9):
                i += 2
                continue
            seg_len = struct.unpack(">H", data[i + 2 : i + 4])[0]
            i += 2 + seg_len
        if w <= 0 or h <= 0:
            raise ValueError(f"Corrupt JPEG header: {path.name}")
    else:
        raise ValueError(f"Unsupported image format (expected PNG or JPEG): {path.name}")
    if w <= 0 or h <= 0 or w > _MAX_IMAGE_DIM or h > _MAX_IMAGE_DIM:
        raise ValueError(f"Image dimensions out of allowed range (1..{_MAX_IMAGE_DIM}): {w}x{h}")
    return int(w), int(h)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(blk)
    return h.hexdigest()


class LoraDatasetStore:
    def __init__(self, conn: sqlite3.Connection, lock: threading.RLock) -> None:
        self.conn = conn
        self._lock = lock

    # --- LoRA Registry (Priority B) ---
    def _row_to_lora(self, r: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": r["id"],
            "name": r["name"],
            "description": r["description"],
            "version": int(r["version"]),
            "file_path": r["file_path"],
            "byte_size": int(r["byte_size"]),
            "sha256": r["sha256"],
            "adapter_format": r["adapter_format"],
            "base_model_id": r["base_model_id"],
            "base_architecture": r["base_architecture"],
            "base_revision": r["base_revision"],
            "trigger_tokens": json.loads(r["trigger_tokens_json"] or "[]"),
            "recommended_strength": float(r["recommended_strength"]),
            "license": r["license"],
            "commercial_allowed": bool(r["commercial_allowed"]),
            "dataset_id": r["dataset_id"],
            "character_id": r["character_id"],
            "project_id": r["project_id"],
            "archived": bool(r["archived"]),
            "metadata": json.loads(r["metadata_json"] or "{}"),
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
        }

    def register_lora(self, data: dict[str, Any]) -> dict[str, Any]:
        fp = Path(str(data["file_path"]))
        base_arch = str(data["base_architecture"])
        # Real safetensors header, dtype, byte-offset, LoRA pair & rank validation (no arbitrary bytes!)
        summary = validate_safetensors_lora(fp, expected_architecture=base_arch)
        sha = _sha256_file(fp)
        byte_size = fp.stat().st_size
        lid = data.get("id") or new_id()
        now = utc_now().isoformat()
        # Restrictive default: unknown license cannot become commercial_allowed=True silently.
        comm = bool(data.get("commercial_allowed", False))
        meta = dict(data.get("metadata") or {})
        meta["safetensors_validation"] = {
            "validation_state": summary.validation_state,
            "inference_verified": False,
            "tensor_count": summary.tensor_count,
            "lora_pair_count": summary.lora_pair_count,
            "ranks": summary.ranks,
            "convention": summary.convention,
            "dtypes": summary.dtypes,
            "header_bytes": summary.header_bytes,
            "header_metadata": summary.metadata,
        }
        with self._lock, self.conn:
            self.conn.execute(
                """
                INSERT INTO lora_adapters (
                    id, name, description, version, file_path, byte_size, sha256, adapter_format,
                    base_model_id, base_architecture, base_revision, trigger_tokens_json,
                    recommended_strength, license, commercial_allowed, dataset_id, character_id,
                    project_id, archived, metadata_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'safetensors', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?)
                """,
                (
                    lid,
                    data["name"],
                    data.get("description", ""),
                    int(data.get("version", 1)),
                    str(fp),
                    byte_size,
                    sha,
                    data["base_model_id"],
                    base_arch,
                    data.get("base_revision", "unpinned"),
                    json.dumps(data.get("trigger_tokens") or []),
                    float(data.get("recommended_strength", 0.8)),
                    data.get("license", "unknown"),
                    1 if comm else 0,
                    data.get("dataset_id"),
                    data.get("character_id"),
                    data.get("project_id"),
                    json.dumps(meta),
                    now,
                    now,
                ),
            )
            return self.get_lora(lid)  # type: ignore[return-value]

    def verify_lora_integrity(self, lora_id: str) -> tuple[bool, str]:
        rec = self.get_lora(lora_id)
        if not rec:
            return False, "LoRA record not found."
        fp = Path(rec["file_path"])
        if not fp.exists() or fp.is_symlink():
            return False, f"LoRA file missing or symlinked: {fp}"
        actual = _sha256_file(fp)
        if actual != rec["sha256"]:
            return False, f"SHA-256 integrity mismatch (expected {rec['sha256'][:12]}, got {actual[:12]})."
        return True, "OK"

    def get_lora(self, lora_id: str) -> dict[str, Any] | None:
        r = self.conn.execute("SELECT * FROM lora_adapters WHERE id = ?", (lora_id,)).fetchone()
        return self._row_to_lora(r) if r else None

    def list_loras(self, *, include_archived: bool = False) -> list[dict[str, Any]]:
        sql = "SELECT * FROM lora_adapters"
        if not include_archived:
            sql += " WHERE archived = 0"
        sql += " ORDER BY created_at DESC"
        return [self._row_to_lora(r) for r in self.conn.execute(sql).fetchall()]

    def delete_lora(self, lora_id: str) -> bool:
        cur = self.conn.execute("SELECT character_id FROM lora_adapters WHERE id = ?", (lora_id,)).fetchone()
        if cur and cur["character_id"]:
            raise ValueError(f"LoRA '{lora_id}' is assigned to character '{cur['character_id']}'; unassign or archive it instead.")
        with self._lock, self.conn:
            res = self.conn.execute("DELETE FROM lora_adapters WHERE id = ?", (lora_id,))
            return res.rowcount > 0

    # --- Dataset Studio (Priority C) ---
    def _row_to_dataset(self, r: sqlite3.Row) -> dict[str, Any]:
        items = self.list_dataset_items(r["id"])
        return {
            "id": r["id"],
            "name": r["name"],
            "description": r["description"],
            "character_id": r["character_id"],
            "project_id": r["project_id"],
            "trigger_token": r["trigger_token"],
            "version": int(r["version"]),
            "rights_confirmed": bool(r["rights_confirmed"]),
            "rights_note": r["rights_note"],
            "commercial_allowed": bool(r["commercial_allowed"]),
            "archived": bool(r["archived"]),
            "item_count": len(items),
            "splits": {
                s: sum(1 for it in items if it["split"] == s and not it["excluded"])
                for s in ("train", "validation", "held_out_eval")
            },
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
        }

    def create_dataset(self, data: dict[str, Any]) -> dict[str, Any]:
        did = data.get("id") or new_id()
        now = utc_now().isoformat()
        with self._lock, self.conn:
            self.conn.execute(
                """
                INSERT INTO character_datasets (
                    id, name, description, character_id, project_id, trigger_token,
                    version, rights_confirmed, rights_note, commercial_allowed, archived,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?, ?, 0, ?, ?)
                """,
                (
                    did,
                    data["name"],
                    data.get("description", ""),
                    data.get("character_id"),
                    data.get("project_id"),
                    data.get("trigger_token", ""),
                    1 if data.get("rights_confirmed") else 0,
                    data.get("rights_note", ""),
                    1 if data.get("commercial_allowed", False) else 0,
                    now,
                    now,
                ),
            )
            return self.get_dataset(did)  # type: ignore[return-value]

    def get_dataset(self, dataset_id: str) -> dict[str, Any] | None:
        r = self.conn.execute("SELECT * FROM character_datasets WHERE id = ?", (dataset_id,)).fetchone()
        return self._row_to_dataset(r) if r else None

    def list_datasets(self) -> list[dict[str, Any]]:
        rows = self.conn.execute("SELECT * FROM character_datasets WHERE archived = 0 ORDER BY created_at DESC").fetchall()
        return [self._row_to_dataset(r) for r in rows]

    def add_dataset_item(self, dataset_id: str, data: dict[str, Any]) -> dict[str, Any]:
        split = str(data.get("split", "train"))
        if split not in _ALLOWED_SPLITS:
            raise ValueError(f"Invalid split '{split}'; expected one of {sorted(_ALLOWED_SPLITS)}")
        ip = Path(str(data["image_path"]))
        if not ip.exists():
            raise FileNotFoundError(f"Dataset image not found: {ip}")
        # Never trust client-provided dimensions: decode PNG/JPEG header directly
        real_w, real_h = _read_image_dimensions(ip)
        sha = _sha256_file(ip)
        # Duplicate detection across ALL splits in the same dataset (prevents eval leakage!)
        dup = self.conn.execute(
            "SELECT id, split FROM character_dataset_items WHERE dataset_id = ? AND sha256 = ?",
            (dataset_id, sha),
        ).fetchone()
        if dup:
            raise ValueError(f"Duplicate image already exists in dataset split '{dup['split']}' (sha256={sha[:12]})")
        iid = new_id()
        now = utc_now().isoformat()
        with self._lock, self.conn:
            self.conn.execute(
                """
                INSERT INTO character_dataset_items (
                    id, dataset_id, asset_id, image_path, sha256, width, height,
                    caption, split, excluded, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (
                    iid,
                    dataset_id,
                    data.get("asset_id"),
                    str(ip),
                    sha,
                    real_w,
                    real_h,
                    data.get("caption", ""),
                    split,
                    now,
                ),
            )
            self.conn.execute(
                "UPDATE character_datasets SET version = version + 1, updated_at = ? WHERE id = ?",
                (now, dataset_id),
            )
        row = self.conn.execute("SELECT * FROM character_dataset_items WHERE id = ?", (iid,)).fetchone()
        assert row is not None
        return dict(row)

    def list_dataset_items(self, dataset_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM character_dataset_items WHERE dataset_id = ? ORDER BY created_at ASC",
            (dataset_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def get_dataset_item(self, dataset_id: str, item_id: str) -> dict[str, Any] | None:
        r = self.conn.execute(
            "SELECT * FROM character_dataset_items WHERE dataset_id = ? AND id = ?",
            (dataset_id, item_id),
        ).fetchone()
        return dict(r) if r else None

    def update_dataset_item(
        self,
        dataset_id: str,
        item_id: str,
        *,
        caption: str | None = None,
        split: str | None = None,
        excluded: bool | None = None,
    ) -> dict[str, Any] | None:
        cur = self.get_dataset_item(dataset_id, item_id)
        if not cur:
            return None
        new_split = split if split is not None else cur["split"]
        if new_split not in _ALLOWED_SPLITS:
            raise ValueError(f"Invalid split '{new_split}'; expected one of {sorted(_ALLOWED_SPLITS)}")
        new_caption = caption if caption is not None else cur["caption"]
        new_excluded = (1 if excluded else 0) if excluded is not None else int(cur["excluded"])
        now = utc_now().isoformat()
        with self._lock, self.conn:
            self.conn.execute(
                "UPDATE character_dataset_items SET caption = ?, split = ?, excluded = ? WHERE id = ? AND dataset_id = ?",
                (new_caption, new_split, new_excluded, item_id, dataset_id),
            )
            self.conn.execute(
                "UPDATE character_datasets SET version = version + 1, updated_at = ? WHERE id = ?",
                (now, dataset_id),
            )
        return self.get_dataset_item(dataset_id, item_id)

    def delete_dataset_item(self, dataset_id: str, item_id: str) -> bool:
        now = utc_now().isoformat()
        with self._lock, self.conn:
            cur = self.conn.execute(
                "DELETE FROM character_dataset_items WHERE dataset_id = ? AND id = ?",
                (dataset_id, item_id),
            )
            if cur.rowcount == 0:
                return False
            self.conn.execute(
                "UPDATE character_datasets SET version = version + 1, updated_at = ? WHERE id = ?",
                (now, dataset_id),
            )
            return True

    def delete_dataset(self, dataset_id: str) -> bool:
        refs = self.conn.execute(
            "SELECT COUNT(*) FROM lora_adapters WHERE dataset_id = ?",
            (dataset_id,),
        ).fetchone()[0]
        if refs > 0:
            raise ValueError(f"Dataset is referenced by {refs} LoRA adapter(s); archive or delete them first.")
        with self._lock, self.conn:
            self.conn.execute("DELETE FROM character_dataset_items WHERE dataset_id = ?", (dataset_id,))
            self.conn.execute("DELETE FROM character_dataset_versions WHERE dataset_id = ?", (dataset_id,))
            cur = self.conn.execute("DELETE FROM character_datasets WHERE id = ?", (dataset_id,))
            return cur.rowcount > 0

    def archive_lora(self, lora_id: str, archived: bool = True) -> dict[str, Any] | None:
        if not self.get_lora(lora_id):
            return None
        now = utc_now().isoformat()
        with self._lock, self.conn:
            self.conn.execute(
                "UPDATE lora_adapters SET archived = ?, updated_at = ? WHERE id = ?",
                (1 if archived else 0, now, lora_id),
            )
        return self.get_lora(lora_id)

    def snapshot_dataset_version(self, dataset_id: str) -> dict[str, Any]:
        """Persist an immutable snapshot manifest for the dataset's current version."""
        ds = self.get_dataset(dataset_id)
        if not ds:
            raise ValueError(f"Dataset '{dataset_id}' not found")
        items = self.list_dataset_items(dataset_id)
        manifest = [
            {
                "id": it["id"],
                "sha256": it["sha256"],
                "image_path": it["image_path"],
                "width": it["width"],
                "height": it["height"],
                "caption": it["caption"],
                "split": it["split"],
                "excluded": bool(it["excluded"]),
            }
            for it in items
        ]
        existing = self.conn.execute(
            "SELECT * FROM character_dataset_versions WHERE dataset_id = ? AND version = ?",
            (dataset_id, ds["version"]),
        ).fetchone()
        if existing:
            out = dict(existing)
            out["manifest"] = json.loads(out.pop("manifest_json"))
            return out
        vid = new_id()
        now = utc_now().isoformat()
        with self._lock, self.conn:
            self.conn.execute(
                """
                INSERT INTO character_dataset_versions (
                    id, dataset_id, version, trigger_token, rights_confirmed,
                    commercial_allowed, manifest_json, item_count, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    vid,
                    dataset_id,
                    ds["version"],
                    ds["trigger_token"],
                    1 if ds["rights_confirmed"] else 0,
                    1 if ds["commercial_allowed"] else 0,
                    json.dumps(manifest),
                    len(manifest),
                    now,
                ),
            )
        row = self.conn.execute("SELECT * FROM character_dataset_versions WHERE id = ?", (vid,)).fetchone()
        assert row is not None
        out = dict(row)
        out["manifest"] = json.loads(out.pop("manifest_json"))
        return out

    def list_dataset_versions(self, dataset_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM character_dataset_versions WHERE dataset_id = ? ORDER BY version DESC",
            (dataset_id,),
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["manifest"] = json.loads(d.pop("manifest_json"))
            out.append(d)
        return out

    def export_training_manifest(self, dataset_id: str, *, version: int | None = None) -> list[dict[str, Any]]:
        """Export only non-excluded `train` items (excludes validation & held_out_eval to prevent leakage)."""
        if version is not None:
            row = self.conn.execute(
                "SELECT manifest_json FROM character_dataset_versions WHERE dataset_id = ? AND version = ?",
                (dataset_id, version),
            ).fetchone()
            if not row:
                raise ValueError(f"Immutable dataset snapshot v{version} not found for '{dataset_id}'")
            items = json.loads(row["manifest_json"])
        else:
            items = self.list_dataset_items(dataset_id)
        return [it for it in items if it["split"] == "train" and not it.get("excluded")]

    def update_lora_assignment(
        self,
        lora_id: str,
        *,
        character_id: str | None = None,
        project_id: str | None = None,
        recommended_strength: float | None = None,
        trigger_tokens: list[str] | None = None,
    ) -> dict[str, Any] | None:
        cur = self.get_lora(lora_id)
        if not cur:
            return None
        now = utc_now().isoformat()
        with self._lock, self.conn:
            self.conn.execute(
                """
                UPDATE lora_adapters
                SET character_id = ?, project_id = ?, recommended_strength = ?,
                    trigger_tokens_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    character_id if character_id is not None else cur["character_id"],
                    project_id if project_id is not None else cur["project_id"],
                    float(recommended_strength) if recommended_strength is not None else cur["recommended_strength"],
                    json.dumps(trigger_tokens) if trigger_tokens is not None else json.dumps(cur["trigger_tokens"]),
                    now,
                    lora_id,
                ),
            )
        return self.get_lora(lora_id)

    def snapshot_dataset_version(self, dataset_id: str) -> dict[str, Any]:
        """Persist an immutable snapshot manifest for the dataset's current version."""
        ds = self.get_dataset(dataset_id)
        if not ds:
            raise ValueError(f"Dataset '{dataset_id}' not found")
        items = self.list_dataset_items(dataset_id)
        manifest = [
            {
                "id": it["id"],
                "sha256": it["sha256"],
                "image_path": it["image_path"],
                "width": it["width"],
                "height": it["height"],
                "caption": it["caption"],
                "split": it["split"],
                "excluded": bool(it["excluded"]),
            }
            for it in items
        ]
        existing = self.conn.execute(
            "SELECT * FROM character_dataset_versions WHERE dataset_id = ? AND version = ?",
            (dataset_id, ds["version"]),
        ).fetchone()
        if existing:
            out = dict(existing)
            out["manifest"] = json.loads(out.pop("manifest_json"))
            return out
        vid = new_id()
        now = utc_now().isoformat()
        with self._lock, self.conn:
            self.conn.execute(
                """
                INSERT INTO character_dataset_versions (
                    id, dataset_id, version, trigger_token, rights_confirmed,
                    commercial_allowed, manifest_json, item_count, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    vid,
                    dataset_id,
                    ds["version"],
                    ds["trigger_token"],
                    1 if ds["rights_confirmed"] else 0,
                    1 if ds["commercial_allowed"] else 0,
                    json.dumps(manifest),
                    len(manifest),
                    now,
                ),
            )
        row = self.conn.execute("SELECT * FROM character_dataset_versions WHERE id = ?", (vid,)).fetchone()
        assert row is not None
        out = dict(row)
        out["manifest"] = json.loads(out.pop("manifest_json"))
        return out

    def list_dataset_versions(self, dataset_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM character_dataset_versions WHERE dataset_id = ? ORDER BY version DESC",
            (dataset_id,),
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["manifest"] = json.loads(d.pop("manifest_json"))
            out.append(d)
        return out

    def export_training_manifest(self, dataset_id: str, *, version: int | None = None) -> list[dict[str, Any]]:
        """Export only non-excluded `train` items (excludes validation & held_out_eval to prevent leakage)."""
        if version is not None:
            row = self.conn.execute(
                "SELECT manifest_json FROM character_dataset_versions WHERE dataset_id = ? AND version = ?",
                (dataset_id, version),
            ).fetchone()
            if not row:
                raise ValueError(f"Immutable dataset snapshot v{version} not found for '{dataset_id}'")
            items = json.loads(row["manifest_json"])
        else:
            items = self.list_dataset_items(dataset_id)
        return [it for it in items if it["split"] == "train" and not it.get("excluded")]
