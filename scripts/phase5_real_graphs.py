#!/usr/bin/env python3
"""P5.6 real hardware validation of Visual Workflow Studio graph templates."""

from __future__ import annotations

import json
import tempfile
import time
from pathlib import Path

from fastapi.testclient import TestClient

from studio.api.app import create_app
from studio.config import Settings

TOKEN = "p5-real-graph-ephemeral"
HEADERS = {"Authorization": f"Bearer {TOKEN}"}


def wait_run(client: TestClient, run_id: str, timeout_s: float = 360.0) -> dict:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        data = client.get(f"/graph-runs/{run_id}", headers=HEADERS).json()
        if data["status"] in {"succeeded", "awaiting_human_approval", "failed", "cancelled", "interrupted"}:
            return data
        time.sleep(0.5)
    raise TimeoutError(f"Graph run {run_id} timed out")


def main() -> int:
    out_path = Path("outputs/benchmarks/phase5_real_graphs.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    results = {}

    with tempfile.TemporaryDirectory(prefix="studio_p5_real_") as tmp:
        root = Path(tmp)
        cfg = Settings(
            data_dir=root / "data",
            cache_dir=root / "cache",
            session_token=TOKEN,
            worker_mode="mflux",
            agent_mode="mlx",
            min_free_disk_gb=2.0,
        )
        app = create_app(cfg)
        with TestClient(app) as client:
            for tpl_id in ["tpl-image-edit", "tpl-multi-agent-campaign", "tpl-quality-retry"]:
                t0 = time.perf_counter()
                resp = client.post(f"/graphs/{tpl_id}/run", headers=HEADERS)
                assert resp.status_code == 202, resp.text
                done = wait_run(client, resp.json()["id"])
                elapsed = round(time.perf_counter() - t0, 2)
                results[tpl_id] = {
                    "run_id": done["id"],
                    "status": done["status"],
                    "elapsed_s": elapsed,
                    "error_message": done.get("error_message"),
                    "node_states": {
                        k: {"status": v["status"], "elapsed_ms": v["elapsed_ms"], "summary": v["summary"]}
                        for k, v in done["node_states"].items()
                    },
                }
                print(f"[{tpl_id}] status={done['status']} elapsed={elapsed}s", flush=True)

    out_path.write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
