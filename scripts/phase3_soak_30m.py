#!/usr/bin/env python3
"""M3.7: Sustained 30-minute mixed-model production soak test on Apple Silicon M4 Pro 24 GB.

Cycles continuously for >= 1800 seconds through:
- Multi-agent campaign: Qwen3-4B-4bit -> Z-Image Turbo Q4 -> Qwen2.5-VL-7B-Instruct-4bit
- FLUX.2 Klein 4B Q4 image editing (source_asset_id provenance)
- Periodic mid-flight cancellation verification
Saves incremental telemetry to outputs/benchmarks/phase3_soak_30m.json after every cycle.
"""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from studio.api.app import create_app
from studio.config import Settings

TOKEN = "m37-soak-30m-ephemeral"
HEADERS = {"Authorization": f"Bearer {TOKEN}"}
TARGET_DURATION_S = 1800.0

PROMPTS = [
    "Minimalist cream ceramic mug on oak table, morning window light",
    "Handcrafted stoneware vase with dried eucalyptus, warm daylight",
    "Artisan linen napkin beside handmade espresso cup, rustic wood",
    "Ceramic pour-over coffee dripper on pale stone counter, diffused light",
]


def memory_free_pct() -> int | None:
    proc = subprocess.run(["memory_pressure"], capture_output=True, text=True, check=False)
    m = re.search(r"System-wide memory free percentage:\s*([0-9]+)%", proc.stdout)
    return int(m.group(1)) if m else None


def swap_used_mb() -> float | None:
    proc = subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True, check=False)
    m = re.search(r"used\s*=\s*([0-9.]+)M", proc.stdout)
    return float(m.group(1)) if m else None


def thermal_state() -> str:
    proc = subprocess.run(["pmset", "-g", "therm"], capture_output=True, text=True, check=False)
    return proc.stdout.strip().replace("\n", " | ")[:240]


def wait_workflow(client: TestClient, run_id: str, timeout_s: float = 360.0) -> dict:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        r = client.get(f"/workflows/{run_id}", headers=HEADERS)
        data = r.json()
        if data["status"] in {"awaiting_human_review", "cancelled", "failed", "interrupted"}:
            return data
        time.sleep(1.0)
    raise TimeoutError(f"Workflow {run_id} timed out")


def wait_job(client: TestClient, job_id: str, timeout_s: float = 240.0) -> dict:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        r = client.get(f"/jobs/{job_id}", headers=HEADERS)
        data = r.json()
        if data["status"] in {"succeeded", "failed", "cancelled", "interrupted"}:
            return data
        time.sleep(0.5)
    raise TimeoutError(f"Job {job_id} timed out")


def write_checkpoint(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, indent=2) + "\n")


def main() -> int:
    out_path = Path("outputs/benchmarks/phase3_soak_30m.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    started_at = datetime.now(timezone.utc).isoformat()
    t_start = time.monotonic()

    summary: dict = {
        "started_at": started_at,
        "target_duration_s": TARGET_DURATION_S,
        "memory_free_pct_start": memory_free_pct(),
        "swap_start_mb": swap_used_mb(),
        "thermal_start": thermal_state(),
        "cycles_completed": 0,
        "cycles_succeeded": 0,
        "cycles_failed": 0,
        "cancel_checks_passed": 0,
        "cycles": [],
        "status": "running",
    }
    write_checkpoint(out_path, summary)

    with tempfile.TemporaryDirectory(prefix="studio_m37_30m_") as tmp:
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
            # Verify project + character assignment under real runtime.
            project = client.post(
                "/projects",
                headers=HEADERS,
                json={"name": "M3.7 Sustained Validation", "description": "30-min mixed-model soak"},
            ).json()
            char = client.post(
                "/characters",
                headers=HEADERS,
                json={
                    "name": "Nordic Mug Line",
                    "appearance": "cream speckled stoneware mug, matte clay foot",
                    "style": "calm editorial window light",
                },
            ).json()
            client.post(
                f"/projects/{project['id']}/assignments",
                headers=HEADERS,
                json={"kind": "characters", "target_id": char["id"]},
            )

            cycle_idx = 0
            while (time.monotonic() - t_start) < TARGET_DURATION_S:
                cycle_idx += 1
                c_start = time.monotonic()
                prompt_brief = PROMPTS[(cycle_idx - 1) % len(PROMPTS)]
                entry: dict = {
                    "cycle": cycle_idx,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "brief": prompt_brief,
                    "elapsed_total_s": round(time.monotonic() - t_start, 2),
                }
                try:
                    # 1) Multi-agent campaign (1 shot per cycle to maximize model-switch coverage)
                    wf = client.post(
                        "/workflows/run",
                        headers=HEADERS,
                        json={
                            "brief": prompt_brief,
                            "model_id": "z-image-turbo-q4",
                            "shot_count": 1,
                            "max_retries": 1,
                            "width": 512,
                            "height": 512,
                            "base_seed": 200 + cycle_idx,
                            "character_id": char["id"],
                            "project_id": project["id"],
                        },
                    )
                    assert wf.status_code == 202, wf.text
                    run_id = wf.json()["workflow_run"]["id"]
                    wf_done = wait_workflow(client, run_id)
                    entry["campaign_status"] = wf_done["status"]

                    assets = client.get("/assets", headers=HEADERS).json()
                    latest_asset = assets[0]

                    # 2) FLUX.2 Klein 4B image edit on the newly generated frame
                    ed = client.post(
                        "/jobs/generate",
                        headers=HEADERS,
                        json={
                            "model_id": "flux2-klein-4b-q4",
                            "prompt": "Warm sunset glow through the window, slightly deeper shadows",
                            "width": 512,
                            "height": 512,
                            "steps": 4,
                            "seed": 500 + cycle_idx,
                            "source_asset_id": latest_asset["id"],
                            "project_id": project["id"],
                        },
                    )
                    assert ed.status_code == 202, ed.text
                    ed_done = wait_job(client, ed.json()["job"]["id"])
                    entry["edit_status"] = ed_done["status"]

                    # 3) Every 5th cycle, verify mid-flight cancellation does not revert.
                    if cycle_idx % 5 == 0:
                        cw = client.post(
                            "/workflows/run",
                            headers=HEADERS,
                            json={"brief": "Cancel verification run", "shot_count": 2},
                        )
                        assert cw.status_code == 202
                        c_id = cw.json()["workflow_run"]["id"]
                        time.sleep(1.5)
                        cr = client.post(f"/workflows/{c_id}/cancel", headers=HEADERS)
                        assert cr.status_code == 200 and cr.json()["status"] == "cancelled"
                        time.sleep(2.0)
                        recheck = client.get(f"/workflows/{c_id}", headers=HEADERS).json()
                        assert recheck["status"] == "cancelled"
                        summary["cancel_checks_passed"] += 1
                        entry["cancel_check"] = "passed"

                    entry["cycle_elapsed_s"] = round(time.monotonic() - c_start, 2)
                    entry["memory_free_pct"] = memory_free_pct()
                    entry["swap_used_mb"] = swap_used_mb()
                    entry["thermal"] = thermal_state()
                    entry["ok"] = (
                        wf_done["status"] == "awaiting_human_review"
                        and ed_done["status"] == "succeeded"
                    )
                    if entry["ok"]:
                        summary["cycles_succeeded"] += 1
                    else:
                        summary["cycles_failed"] += 1
                except Exception as exc:
                    entry["ok"] = False
                    entry["error"] = str(exc)
                    entry["memory_free_pct"] = memory_free_pct()
                    entry["swap_used_mb"] = swap_used_mb()
                    entry["thermal"] = thermal_state()
                    summary["cycles_failed"] += 1

                summary["cycles_completed"] = cycle_idx
                summary["cycles"].append(entry)
                write_checkpoint(out_path, summary)
                print(
                    f"[cycle {cycle_idx}] elapsed={entry['elapsed_total_s']}s "
                    f"ok={entry['ok']} free={entry.get('memory_free_pct')}% "
                    f"swap={entry.get('swap_used_mb')}MB",
                    flush=True,
                )

    summary["finished_at"] = datetime.now(timezone.utc).isoformat()
    summary["total_duration_s"] = round(time.monotonic() - t_start, 2)
    summary["memory_free_pct_end"] = memory_free_pct()
    summary["swap_end_mb"] = swap_used_mb()
    summary["swap_delta_mb"] = (
        round(summary["swap_end_mb"] - summary["swap_start_mb"], 2)
        if summary["swap_start_mb"] is not None and summary["swap_end_mb"] is not None
        else None
    )
    summary["thermal_end"] = thermal_state()
    summary["status"] = "completed"
    write_checkpoint(out_path, summary)
    print(json.dumps({k: v for k, v in summary.items() if k != "cycles"}, indent=2))
    return 0 if summary["cycles_failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
