#!/usr/bin/env python3
"""Phase 5.1 (V7): Sustained 60-minute mixed-model stability benchmark.

Runs on Apple Silicon M4 Pro 24 GB unified memory using the 4 installed,
verified Apache-2.0 models:
- Qwen3-4B-4bit (planner / prompt revision)
- Z-Image Turbo Q4 (image generation)
- Qwen2.5-VL-7B-Instruct-4bit (visual quality review)
- FLUX.2 Klein 4B Q4 (image editing)

Includes:
- Real graph workflows (alternating tpl-multi-agent-campaign & tpl-quality-retry)
- Real FLUX.2 image editing (tpl-image-edit / /jobs/generate)
- Periodic mid-flight workflow cancellation + latency measurement
- Safety stop if memory free < 10% or disk free < 5.0 GB
- Incremental checkpointing to docs/verification/evidence/phase51_soak_60m.json
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from studio.api.app import create_app
from studio.config import Settings

TOKEN = "p51-soak-60m-ephemeral"
HEADERS = {"Authorization": f"Bearer {TOKEN}"}
TARGET_DURATION_S = 3600.0
MIN_SAFE_MEM_FREE_PCT = 10
MIN_SAFE_DISK_FREE_GB = 5.0

PROMPTS = [
    "Minimalist cream ceramic mug on oak table, morning window light",
    "Handcrafted stoneware vase with dried eucalyptus, warm daylight",
    "Artisan linen napkin beside handmade espresso cup, rustic wood",
    "Ceramic pour-over coffee dripper on pale stone counter, diffused light",
    "Matte terracotta planter on birch shelf, soft north window light",
    "Handmade speckled bowl with citrus fruit, quiet kitchen morning",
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


def disk_free_gb(path: Path) -> float:
    usage = shutil.disk_usage(path)
    return round(usage.free / (1024 ** 3), 2)


def wait_workflow(client: TestClient, run_id: str, timeout_s: float = 360.0) -> dict:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        r = client.get(f"/workflows/{run_id}", headers=HEADERS)
        data = r.json()
        if data["status"] in {"awaiting_human_review", "cancelled", "failed", "interrupted"}:
            return data
        time.sleep(1.0)
    raise TimeoutError(f"Workflow {run_id} timed out")


def wait_graph_run(client: TestClient, run_id: str, timeout_s: float = 360.0) -> dict:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        r = client.get(f"/graph-runs/{run_id}", headers=HEADERS)
        data = r.json()
        if data["status"] in {"succeeded", "awaiting_human_approval", "cancelled", "failed", "interrupted"}:
            return data
        time.sleep(0.75)
    raise TimeoutError(f"Graph run {run_id} timed out")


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
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n")


def main() -> int:
    out_path = Path("docs/verification/evidence/phase51_soak_60m.json")
    started_at = datetime.now(timezone.utc).isoformat()
    t_start = time.monotonic()
    cwd = Path.cwd()

    summary: dict = {
        "benchmark": "phase51_soak_60m",
        "started_at": started_at,
        "target_duration_s": TARGET_DURATION_S,
        "memory_free_pct_start": memory_free_pct(),
        "swap_start_mb": swap_used_mb(),
        "disk_free_gb_start": disk_free_gb(cwd),
        "thermal_start": thermal_state(),
        "cycles_completed": 0,
        "cycles_succeeded": 0,
        "cycles_failed": 0,
        "operations_succeeded": 0,
        "operations_failed": 0,
        "cancel_checks_passed": 0,
        "cancel_latencies_s": [],
        "stopped_early_reason": None,
        "cycles": [],
        "status": "running",
    }
    write_checkpoint(out_path, summary)

    with tempfile.TemporaryDirectory(prefix="studio_p51_60m_") as tmp:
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
            project = client.post(
                "/projects",
                headers=HEADERS,
                json={"name": "Phase 5.1 60m Stability", "description": "Isolated sustained workload"},
            ).json()
            char = client.post(
                "/characters",
                headers=HEADERS,
                json={
                    "name": "Ceramic Studio Ref",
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
                # Safety checks before starting each cycle
                mem_now = memory_free_pct()
                disk_now = disk_free_gb(cwd)
                if mem_now is not None and mem_now < MIN_SAFE_MEM_FREE_PCT:
                    summary["stopped_early_reason"] = f"Low memory free percentage: {mem_now}% < {MIN_SAFE_MEM_FREE_PCT}%"
                    break
                if disk_now < MIN_SAFE_DISK_FREE_GB:
                    summary["stopped_early_reason"] = f"Low disk free: {disk_now} GB < {MIN_SAFE_DISK_FREE_GB} GB"
                    break

                cycle_idx += 1
                c_start = time.monotonic()
                prompt_brief = PROMPTS[(cycle_idx - 1) % len(PROMPTS)]
                entry: dict = {
                    "cycle": cycle_idx,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "brief": prompt_brief,
                    "elapsed_total_s": round(time.monotonic() - t_start, 2),
                }
                cycle_ok = True
                try:
                    # 1) Alternating real graph execution: tpl-quality-retry vs tpl-multi-agent-campaign
                    tpl_id = "tpl-quality-retry" if (cycle_idx % 2 == 1) else "tpl-multi-agent-campaign"
                    entry["graph_template"] = tpl_id
                    g0 = time.perf_counter()
                    gr = client.post(f"/graphs/{tpl_id}/run", headers=HEADERS)
                    assert gr.status_code == 202, gr.text
                    g_done = wait_graph_run(client, gr.json()["id"])
                    entry["graph_status"] = g_done["status"]
                    entry["graph_latency_s"] = round(time.perf_counter() - g0, 2)
                    expected_g_status = (
                        "awaiting_human_approval" if tpl_id == "tpl-multi-agent-campaign" else "succeeded"
                    )
                    if g_done["status"] == expected_g_status:
                        summary["operations_succeeded"] += 1
                    else:
                        summary["operations_failed"] += 1
                        cycle_ok = False

                    # If quality-retry succeeded, capture output summary for asset-id check
                    if tpl_id == "tpl-quality-retry" and "n6" in g_done.get("node_states", {}):
                        entry["n6_summary"] = g_done["node_states"]["n6"].get("summary")

                    # 2) Real FLUX.2 Klein 4B image edit on latest generated asset
                    assets = client.get("/assets", headers=HEADERS).json()
                    if assets:
                        latest_asset = assets[0]
                        e0 = time.perf_counter()
                        ed = client.post(
                            "/jobs/generate",
                            headers=HEADERS,
                            json={
                                "model_id": "flux2-klein-4b-q4",
                                "prompt": "Warm sunset glow through the window, slightly deeper shadows",
                                "width": 512,
                                "height": 512,
                                "steps": 4,
                                "seed": 700 + cycle_idx,
                                "source_asset_id": latest_asset["id"],
                                "project_id": project["id"],
                            },
                        )
                        assert ed.status_code == 202, ed.text
                        ed_done = wait_job(client, ed.json()["job"]["id"])
                        entry["edit_status"] = ed_done["status"]
                        entry["edit_latency_s"] = round(time.perf_counter() - e0, 2)
                        if ed_done["status"] == "succeeded":
                            summary["operations_succeeded"] += 1
                        else:
                            summary["operations_failed"] += 1
                            cycle_ok = False
                    else:
                        entry["edit_status"] = "skipped_no_asset"

                    # 3) Every 3rd cycle: standalone campaign workflow + mid-flight cancel test
                    if cycle_idx % 3 == 0:
                        cw = client.post(
                            "/workflows/run",
                            headers=HEADERS,
                            json={"brief": "Cancel verification run", "shot_count": 2},
                        )
                        assert cw.status_code == 202, cw.text
                        c_id = cw.json()["workflow_run"]["id"]
                        time.sleep(1.5)
                        ct0 = time.perf_counter()
                        cr = client.post(f"/workflows/{c_id}/cancel", headers=HEADERS)
                        assert cr.status_code == 200 and cr.json()["status"] == "cancelled"
                        cancel_latency = round(time.perf_counter() - ct0, 3)
                        time.sleep(2.0)
                        recheck = client.get(f"/workflows/{c_id}", headers=HEADERS).json()
                        assert recheck["status"] == "cancelled"
                        summary["cancel_checks_passed"] += 1
                        summary["cancel_latencies_s"].append(cancel_latency)
                        entry["cancel_check"] = "passed"
                        entry["cancel_latency_s"] = cancel_latency
                        summary["operations_succeeded"] += 1

                    # 4) Every 4th cycle: verify full /workflows/run multi-agent pipeline (LLM -> Image -> VLM)
                    if cycle_idx % 4 == 0:
                        w0 = time.perf_counter()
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
                                "base_seed": 900 + cycle_idx,
                                "character_id": char["id"],
                                "project_id": project["id"],
                            },
                        )
                        assert wf.status_code == 202, wf.text
                        wf_done = wait_workflow(client, wf.json()["workflow_run"]["id"])
                        entry["campaign_status"] = wf_done["status"]
                        entry["campaign_latency_s"] = round(time.perf_counter() - w0, 2)
                        if wf_done["status"] == "awaiting_human_review":
                            summary["operations_succeeded"] += 1
                        else:
                            summary["operations_failed"] += 1
                            cycle_ok = False

                except Exception as exc:
                    cycle_ok = False
                    entry["error"] = str(exc)
                    summary["operations_failed"] += 1

                entry["cycle_elapsed_s"] = round(time.monotonic() - c_start, 2)
                entry["memory_free_pct"] = memory_free_pct()
                entry["swap_used_mb"] = swap_used_mb()
                entry["disk_free_gb"] = disk_free_gb(cwd)
                entry["thermal"] = thermal_state()
                entry["ok"] = cycle_ok

                if cycle_ok:
                    summary["cycles_succeeded"] += 1
                else:
                    summary["cycles_failed"] += 1

                summary["cycles_completed"] = cycle_idx
                summary["cycles"].append(entry)
                write_checkpoint(out_path, summary)
                print(
                    f"[cycle {cycle_idx}] elapsed={entry['elapsed_total_s']}s "
                    f"tpl={entry.get('graph_template')} ok={entry['ok']} "
                    f"free={entry.get('memory_free_pct')}% swap={entry.get('swap_used_mb')}MB "
                    f"disk={entry.get('disk_free_gb')}GB",
                    flush=True,
                )

    summary["finished_at"] = datetime.now(timezone.utc).isoformat()
    summary["total_duration_s"] = round(time.monotonic() - t_start, 2)
    summary["memory_free_pct_end"] = memory_free_pct()
    summary["swap_end_mb"] = swap_used_mb()
    summary["disk_free_gb_end"] = disk_free_gb(cwd)
    summary["swap_delta_mb"] = (
        round(summary["swap_end_mb"] - summary["swap_start_mb"], 2)
        if summary["swap_start_mb"] is not None and summary["swap_end_mb"] is not None
        else None
    )
    summary["thermal_end"] = thermal_state()
    summary["status"] = "completed" if summary["stopped_early_reason"] is None else "stopped_early"
    write_checkpoint(out_path, summary)
    print(json.dumps({k: v for k, v in summary.items() if k != "cycles"}, indent=2))
    return 0 if summary["cycles_failed"] == 0 and summary["stopped_early_reason"] is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
