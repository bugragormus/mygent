#!/usr/bin/env python3
"""M5 soak test: 10 real 512x512 generations through FastAPI + SQLite WAL + MfluxAdapter."""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
import time
from pathlib import Path

from fastapi.testclient import TestClient

from studio.adapters.mflux import MfluxAdapter
from studio.api.app import create_app
from studio.config import Settings

TOKEN = "m5-soak-local-token-ephemeral"
HEADERS = {"Authorization": f"Bearer {TOKEN}"}
COUNT = 10


def memory_free_pct() -> int | None:
    proc = subprocess.run(
        ["memory_pressure"], capture_output=True, text=True, check=False
    )
    m = re.search(r"System-wide memory free percentage:\s*([0-9]+)%", proc.stdout)
    return int(m.group(1)) if m else None


def swap_used_mb() -> float | None:
    proc = subprocess.run(
        ["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True, check=False
    )
    m = re.search(r"used\s*=\s*([0-9.]+)M", proc.stdout)
    return float(m.group(1)) if m else None


def main() -> int:
    out_summary = Path("outputs/benchmarks/m5_soak_summary.json")
    out_summary.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="studio_m5_soak_") as tmp:
        root = Path(tmp)
        cfg = Settings(
            data_dir=root / "data",
            cache_dir=root / "cache",
            session_token=TOKEN,
            worker_mode="mflux",
            min_free_disk_gb=2.0,
        )
        app = create_app(cfg, adapter=MfluxAdapter(cache_limit_gb=12))
        t_start = time.perf_counter()
        swap_start = swap_used_mb()
        mem_start = memory_free_pct()
        results = []

        with TestClient(app) as client:
            # Queue all 10 jobs up front to stress the persistent queue + single-worker scheduler.
            job_ids = []
            for i in range(COUNT):
                resp = client.post(
                    "/jobs/generate",
                    headers=HEADERS,
                    json={
                        "model_id": "z-image-turbo-q4",
                        "prompt": f"Minimalist ceramic coffee cup on oak table, morning window light, variation {i + 1}",
                        "width": 512,
                        "height": 512,
                        "steps": 9,
                        "seed": 100 + i,
                        "idempotency_key": f"m5-soak-{i + 1}",
                    },
                )
                assert resp.status_code == 202, resp.text
                job_ids.append(resp.json()["job"]["id"])

            deadline = time.monotonic() + 900.0
            pending = set(job_ids)
            while pending and time.monotonic() < deadline:
                for jid in list(pending):
                    data = client.get(f"/jobs/{jid}", headers=HEADERS).json()
                    if data["status"] in {"succeeded", "failed", "cancelled", "interrupted"}:
                        pending.remove(jid)
                        results.append(
                            {
                                "job_id": jid,
                                "status": data["status"],
                                "asset_id": data["asset_id"],
                                "memory_free_pct": memory_free_pct(),
                                "swap_used_mb": swap_used_mb(),
                            }
                        )
                        print(
                            f"[{len(results)}/{COUNT}] {jid[:8]} -> {data['status']} "
                            f"(free={results[-1]['memory_free_pct']}%, swap={results[-1]['swap_used_mb']}MB)",
                            flush=True,
                        )
                if pending:
                    time.sleep(1.0)

            assets = client.get("/assets", headers=HEADERS).json()
            assert len(assets) == COUNT, f"Expected {COUNT} assets, got {len(assets)}"
            assert all(a["sha256"] and a["byte_size"] > 0 for a in assets)

        summary = {
            "count": COUNT,
            "succeeded": sum(1 for r in results if r["status"] == "succeeded"),
            "failed": sum(1 for r in results if r["status"] != "succeeded"),
            "total_elapsed_s": round(time.perf_counter() - t_start, 2),
            "memory_free_pct_start": mem_start,
            "memory_free_pct_end": memory_free_pct(),
            "swap_start_mb": swap_start,
            "swap_end_mb": swap_used_mb(),
            "jobs": results,
        }
        out_summary.write_text(json.dumps(summary, indent=2) + "\n")
        print(json.dumps(summary, indent=2))
        return 0 if summary["succeeded"] == COUNT else 1


if __name__ == "__main__":
    raise SystemExit(main())
