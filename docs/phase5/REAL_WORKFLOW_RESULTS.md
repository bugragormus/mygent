# Phase 5 — Real Hardware Workflow Results (P5.6)

**Date:** 2026-12-25  
**Script:** [phase5_real_graphs.py](../../scripts/phase5_real_graphs.py)  
**Raw Output:** `outputs/benchmarks/phase5_real_graphs.json` (gitignored)

## Summary
| Template | Final Status | Total Elapsed | Key Node Timings |
|---|---|---|---|
| **`tpl-image-edit`** | **`succeeded`** | **`36.93 s`** | `Z-Image Turbo Q4`: `21.6 s` → `FLUX.2 Klein 4B Q4` edit: `14.9 s` |
| **`tpl-multi-agent-campaign`** | **`awaiting_human_approval`** | **`35.93 s`** | `Qwen3-4B-4bit`: `3.5 s` → `Z-Image Turbo Q4`: `22.4 s` → `Qwen2.5-VL-7B`: `9.8 s` (`pass`) → halted at `Human Approval` |
| **`tpl-quality-retry`** | **`succeeded`** | **`30.33 s`** | `Z-Image Turbo Q4`: `21.6 s` → `Qwen2.5-VL-7B`: `8.3 s` (`pass`) → `Conditional: true` → `n5` **`skipped`** → `n6` **`succeeded`** |

All 3 real hardware graph workflows executed through the live FastAPI backend with global resource scheduling, zero overlapping heavy MLX processes, and zero failures.

> Minor cosmetic note caught in output: in `tpl-quality-retry`, `n6` (`asset_output`) received the `review` dict payload via edge `e6` (`n4.true → n6.image`) and formatted its summary string as `Output asset {'id': '` instead of extracting `asset_id`. Tracked in [REMAINING_ISSUES.md](REMAINING_ISSUES.md).
