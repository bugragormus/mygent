"""SQLite persistence for Product Studio (Phase 9 — migration v11)."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _row_to_product(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "project_id": row["project_id"],
        "name": row["name"],
        "description": row["description"],
        "category": row["category"],
        "brand_name": row["brand_name"],
        "reference_asset_ids": json.loads(row["reference_asset_ids_json"] or "[]"),
        "locked_reference_ids": json.loads(row["locked_reference_ids_json"] or "[]"),
        "is_locked": bool(row["is_locked"]),
        "is_synthetic": bool(row["is_synthetic"]),
        "commercial_status": row["commercial_status"],
        "schema_version": int(row["schema_version"]),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


class ProductStore:
    def __init__(self, conn: sqlite3.Connection, lock: threading.RLock) -> None:
        self._conn = conn
        self._lock = lock

    def list_products(self, *, project_id: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            if project_id:
                rows = self._conn.execute(
                    "SELECT * FROM products WHERE project_id=? ORDER BY updated_at DESC",
                    (project_id,),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT * FROM products ORDER BY updated_at DESC"
                ).fetchall()
            return [_row_to_product(r) for r in rows]

    def get_product(self, product_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM products WHERE id=?",
                (product_id,),
            ).fetchone()
            return _row_to_product(row) if row else None

    def create_product(
        self,
        *,
        name: str,
        description: str = "",
        category: str = "",
        brand_name: str = "",
        project_id: str | None = None,
        reference_asset_ids: list[str] | None = None,
        is_synthetic: bool = False,
        commercial_status: str = "restricted",
    ) -> dict[str, Any]:
        pid = str(uuid4())
        now = _now_iso()
        refs = list(reference_asset_ids or [])
        with self._lock, self._conn:
            self._conn.execute(
                """
                INSERT INTO products (
                    id, project_id, name, description, category, brand_name,
                    reference_asset_ids_json, locked_reference_ids_json,
                    is_locked, is_synthetic, commercial_status,
                    schema_version, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, '[]', 0, ?, ?, 1, ?, ?)
                """,
                (
                    pid,
                    project_id,
                    name.strip(),
                    description.strip(),
                    category.strip(),
                    brand_name.strip(),
                    json.dumps(refs),
                    1 if is_synthetic else 0,
                    commercial_status,
                    now,
                    now,
                ),
            )
        out = self.get_product(pid)
        assert out is not None
        return out

    def update_product(self, product_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        cur = self.get_product(product_id)
        if not cur:
            return None
        allowed = {
            "project_id",
            "name",
            "description",
            "category",
            "brand_name",
            "reference_asset_ids",
            "locked_reference_ids",
            "is_locked",
            "is_synthetic",
            "commercial_status",
        }
        merged = dict(cur)
        for k, v in updates.items():
            if k in allowed and v is not None:
                merged[k] = v
        now = _now_iso()
        with self._lock, self._conn:
            self._conn.execute(
                """
                UPDATE products
                SET project_id=?, name=?, description=?, category=?, brand_name=?,
                    reference_asset_ids_json=?, locked_reference_ids_json=?,
                    is_locked=?, is_synthetic=?, commercial_status=?, updated_at=?
                WHERE id=?
                """,
                (
                    merged["project_id"],
                    str(merged["name"]).strip(),
                    str(merged["description"]).strip(),
                    str(merged["category"]).strip(),
                    str(merged["brand_name"]).strip(),
                    json.dumps(list(merged["reference_asset_ids"])),
                    json.dumps(list(merged["locked_reference_ids"])),
                    1 if merged["is_locked"] else 0,
                    1 if merged["is_synthetic"] else 0,
                    merged["commercial_status"],
                    now,
                    product_id,
                ),
            )
        return self.get_product(product_id)

    def duplicate_product(self, product_id: str) -> dict[str, Any] | None:
        cur = self.get_product(product_id)
        if not cur:
            return None
        return self.create_product(
            name=f"{cur['name']} (Copy)",
            description=cur["description"],
            category=cur["category"],
            brand_name=cur["brand_name"],
            project_id=cur["project_id"],
            reference_asset_ids=list(cur["reference_asset_ids"]),
            is_synthetic=cur["is_synthetic"],
            commercial_status=cur["commercial_status"],
        )

    def delete_product(self, product_id: str) -> bool:
        with self._lock, self._conn:
            res = self._conn.execute("DELETE FROM products WHERE id=?", (product_id,))
            return res.rowcount > 0
