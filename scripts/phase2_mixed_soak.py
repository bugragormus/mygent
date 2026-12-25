#!/usr/bin/env python3
"""Phase 2 real hardware verification & mixed-model soak test through the backend API.

Exercises:
1. Real multi-agent campaign: Qwen3-4B-4bit planner -> Z-Image Turbo Q4 -> Qwen2.5-VL-7B reviewer
2. Real FLUX.2 Klein 4B Q4 image-edit via POST /jobs/generate (source_asset_id -> parent_ids)
3. Real commercial export enforcement (allowed=200, unknown=403, internal=200)
4. Real memory, swap, latency, and thermal-state telemetry
"""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
import time
from pathlib import Path

from fastapi.testclient import TestClient

from studio.api.app import create_app
from studio.config import Settings
from studio.domain.models import Asset, CommercialStatus
from studio.storage.assets import make_asset_relative_path, safe_resolve

TOKEN = "phase2-mixed-soak-ephemeral"
HEADERS = {"Authorization": f"Bearer {TOKEN}"}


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


def wait_workflow(client: TestClient, run_id: str, timeout_s: float = 420.0) -> dict:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        r = client.get(f"/workflows/{run_id}", headers=HEADERS)
        assert r.status_code == 200
        data = r.json()
        if data["status"] in {"awaiting_human_review", "cancelled", "failed", "interrupted"}:
            return data
        time.sleep(1.0)
    raise TimeoutError(f"Workflow {run_id} did not complete within {timeout_s}s")


def wait_job(client: TestClient, job_id: str, timeout_s: float = 240.0) -> dict:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        r = client.get(f"/jobs/{job_id}", headers=HEADERS)
        assert r.status_code == 200
        data = r.json()
        if data["status"] in {"succeeded", "failed", "cancelled", "interrupted"}:
            return data
        time.sleep(0.5)
    raise TimeoutError(f"Job {job_id} did not complete within {timeout_s}s")


def main() -> int:
    out_path = Path("outputs/benchmarks/phase2_mixed_soak.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="studio_phase2_soak_") as tmp:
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
        t_total = time.perf_counter()
        metrics_start = {
            "memory_free_pct": memory_free_pct(),
            "swap_used_mb": swap_used_mb(),
            "thermal": thermal_state(),
        }

        with TestClient(app) as client:
            # 1) Real multi-agent campaign (Qwen3-4B -> Z-Image Turbo Q4 -> Qwen2.5-VL-7B)
            t_wf = time.perf_counter()
            char = client.post(
                "/characters",
                headers=HEADERS,
                json={
                    "name": "Artisan Mug Series",
                    "appearance": "matte cream stoneware mug with unglazed clay base",
                    "style": "minimalist natural window daylight",
                },
            ).json()

            wf_resp = client.post(
                "/workflows/run",
                headers=HEADERS,
                json={
                    "brief": "Minimalist artisan ceramic coffee mug on a wooden table",
                    "model_id": "z-image-turbo-q4",
                    "shot_count": 2,
                    "max_retries": 1,
                    "width": 512,
                    "height": 512,
                    "character_id": char["id"],
                },
            )
            assert wf_resp.status_code == 202, wf_resp.text
            run_id = wf_resp.json()["workflow_run"]["id"]
            wf_done = wait_workflow(client, run_id)
            wf_elapsed = round(time.perf_counter() - t_wf, 2)

            assets = client.get("/assets", headers=HEADERS).json()
            assert len(assets) >= 2, f"Expected >=2 assets from campaign, got {len(assets)}"
            reviews_summary = []
            for a in assets:
                revs = client.get(f"/assets/{a['id']}/reviews", headers=HEADERS).json()
                reviews_summary.append(
                    {
                        "asset_id": a["id"],
                        "model_id": a["model_id"],
                        "pinned_local": a["params"].get("pinned_local"),
                        "peak_mlx_memory_mb": a["params"].get("peak_mlx_memory_mb"),
                        "review_count": len(revs),
                        "verdicts": [r["verdict"] for r in revs],
                        "reviewer_models": [r["reviewer_model"] for r in revs],
                    }
                )

            # 2) Real FLUX.2 Klein 4B Q4 image edit through the backend API
            source_asset = assets[0]
            t_edit = time.perf_counter()
            edit_resp = client.post(
                "/jobs/generate",
                headers=HEADERS,
                json={
                    "model_id": "flux2-klein-4b-q4",
                    "prompt": "Warm golden sunset light streaming through the window, cozy autumn atmosphere",
                    "width": 512,
                    "height": 512,
                    "steps": 4,
                    "seed": 77,
                    "source_asset_id": source_asset["id"],
                },
            )
            assert edit_resp.status_code == 202, edit_resp.text
            edit_job = wait_job(client, edit_resp.json()["job"]["id"])
            edit_elapsed = round(time.perf_counter() - t_edit, 2)
            assert edit_job["status"] == "succeeded", edit_job
            edited_asset = client.get(
                f"/assets/{edit_job['asset_id']}", headers=HEADERS
            ).json()
            assert edited_asset["parent_ids"] == [source_asset["id"]]

            # 3) Real export policy verification (allowed=200, unknown=403 commercial, internal=200)
            allowed_comm = client.get(
                f"/assets/{edited_asset['id']}/export?mode=commercial", headers=HEADERS
            )
            assert allowed_comm.status_code == 200
            png_bytes = allowed_comm.content

            unknown_id = "phase2-unknown-policy-check"
            rel = make_asset_relative_path(unknown_id, ".png")
            out_file = safe_resolve(cfg.assets_dir, rel)
            out_file.parent.mkdir(parents=True, exist_ok=True)
            out_file.write_bytes(png_bytes)
            app.state.repo.create_asset(
                Asset(
                    id=unknown_id,
                    relative_path=rel,
                    sha256="0" * 64,
                    byte_size=len(png_bytes),
                    width=512,
                    height=512,
                    prompt="research-only policy test",
                    seed=1,
                    model_id="chatr-omni-2.1-mlx-4bit",
                    model_revision="unpinned",
                    synthetic_label=True,
                    commercial_status=CommercialStatus.UNKNOWN,
                )
            )
            unknown_internal = client.get(
                f"/assets/{unknown_id}/export?mode=internal", headers=HEADERS
            )
            unknown_commercial = client.get(
                f"/assets/{unknown_id}/export?mode=commercial", headers=HEADERS
            )
            assert unknown_internal.status_code == 200
            assert unknown_commercial.status_code == 403

        metrics_end = {
            "memory_free_pct": memory_free_pct(),
            "swap_used_mb": swap_used_mb(),
            "thermal": thermal_state(),
        }
        summary = {
            "total_elapsed_s": round(time.perf_counter() - t_total, 2),
            "campaign": {
                "run_id": run_id,
                "status": wf_done["status"],
                "retry_count": wf_done["retry_count"],
                "elapsed_s": wf_elapsed,
                "generated_assets": reviews_summary,
            },
            "flux2_edit": {
                "job_id": edit_job["id"],
                "status": edit_job["status"],
                "elapsed_s": edit_elapsed,
                "source_asset_id": source_asset["id"],
                "edited_asset_id": edited_asset["id"],
                "parent_ids": edited_asset["parent_ids"],
                "pinned_local": edited_asset["params"].get("pinned_local"),
                "peak_mlx_memory_mb": edited_asset["params"].get("peak_mlx_memory_mb"),
                "architecture": edited_asset["params"].get("architecture"),
            },
            "export_policy": {
                "allowed_commercial_status": allowed_comm.status_code,
                "unknown_internal_status": unknown_internal.status_code,
                "unknown_commercial_status": unknown_commercial.status_code,
            },
            "metrics_start": metrics_start,
            "metrics_end": metrics_end,
            "swap_delta_mb": (
                round(metrics_end["swap_used_mb"] - metrics_start["swap_used_mb"], 2)
                if metrics_start["swap_used_mb"] is not None
                and metrics_end["swap_used_mb"] is not None
                else None
            ),
        }
        out_path.write_text(json.dumps(summary, indent=2) + "\n")
        print(json.dumps(summary, indent=2))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
