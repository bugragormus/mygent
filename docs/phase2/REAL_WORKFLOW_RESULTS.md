# Phase 2 Real Workflow Results

**Date:** 2026-12-25  
**Script:** [phase2_mixed_soak.py](../../scripts/phase2_mixed_soak.py)  
**Raw Output:** `outputs/benchmarks/phase2_mixed_soak.json` (gitignored)

## 1. Real Multi-Agent Campaign (via Backend API)
- **Endpoint:** `POST /workflows/run` (`worker_mode=mflux`, `agent_mode=mlx`, `shot_count=2`, `max_retries=1`, `512×512`)
- **Pipeline Executed:** `Qwen3-4B-4bit` (planner) → `Z-Image Turbo Q4` ×2 (generator) → `Qwen2.5-VL-7B-Instruct-4bit` ×2 (reviewer), all serialized through `Scheduler.acquire_heavy_slot()`.
- **Workflow ID:** `58939ad2-89f5-4c1f-b5bc-3b9e2983c4e6`
- **Final Status:** `awaiting_human_review` (human approval still required)
- **Retries Used:** `0`
- **Total Campaign Elapsed:** **`63.37 s`**

| Asset ID | Model | `pinned_local` | Peak MLX (MB) | Review Count | Verdict | Reviewer Model |
|---|---|---|---|---|---|---|
| `4af7da9b-e535-454d-9f08-783c2634cbe7` | `z-image-turbo-q4` | `true` | `4311.0` | `1` | `pass` | `mlx-community/Qwen2.5-VL-7B-Instruct-4bit` |
| `65060967-1ceb-469f-a280-41cdb50fd064` | `z-image-turbo-q4` | `true` | `4311.0` | `1` | `pass` | `mlx-community/Qwen2.5-VL-7B-Instruct-4bit` |

## 2. Real End-to-End FLUX.2 Klein 4B Q4 Image Edit (via Backend API)
- **Endpoint:** `POST /jobs/generate` (`model_id=flux2-klein-4b-q4`, `source_asset_id=4af7da9b-e535-454d-9f08-783c2634cbe7`, `steps=4`, `512×512`)
- **Job ID:** `f40558a9-ee2c-4cb2-91a5-08a46fde4f08`
- **Status:** `succeeded`
- **Elapsed:** **`15.18 s`**
- **Architecture Routed:** `flux2-klein-4b` (`mflux-generate-flux2-edit`)
- **Pinned Local Snapshot:** `true`
- **Peak MLX Memory:** **`3840.0 MB`**
- **Provenance:** `parent_ids = ["4af7da9b-e535-454d-9f08-783c2634cbe7"]`

## 3. Commercial Export Policy Enforcement
- `allowed` asset + `GET /assets/{id}/export?mode=commercial` → HTTP **`200`**
- `unknown` asset + `GET /assets/{id}/export?mode=internal` → HTTP **`200`** (internal preview preserved)
- `unknown` asset + `GET /assets/{id}/export?mode=commercial` → HTTP **`403`** (`COMMERCIAL_EXPORT_BLOCKED`)
