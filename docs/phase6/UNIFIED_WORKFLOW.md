# Phase 6 — Unified Autonomous Production Workflow (`M4`)

**Template ID:** `tpl-ugc-production-enhanced`  
**Machine-readable evidence:** `docs/phase6/evidence/unified_workflow_real.json`

## Real End-to-End Execution (`d2a4c282-b4c2-4856-90e8-e3e970b3e9d7`)
| Node | Type | Model / Runtime | Status | Elapsed | Output |
|---|---|---|---|---|---|
| `n1` | `campaign_brief` | — | `succeeded` | `0 ms` | Brief |
| `n2` | `creative_planner` | `Qwen3-4B-4bit` (`mlx-lm`) | `succeeded` | `3,552 ms` | `Planned 1 shot(s)` |
| `n3` | `image_generation` | `Z-Image Turbo Q4` (`mflux`) | `succeeded` | `21,620 ms` | `27046825` |
| `n4` | `visual_quality_review` | `Qwen2.5-VL-7B-4bit` (`mlx-vlm`) | `succeeded` | `9,093 ms` | `Verdict: pass` |
| `n5` | `ugc_aesthetic_review` | `PhotoAgent-UGC-Reward-7B-GGUF` (`llama-mtmd-cli`) | `succeeded` | `4,256 ms` | `3/5 (ok_answer_tag)` |
| `n6` | `image_upscale` | `SeedVR2 3B` (`mflux-upscale-seedvr2`) | `succeeded` | `9,104 ms` | `9880c812 (512→1024)` |
| `n7` | `human_approval` | Human gate | Paused → `succeeded` | `0 ms` | `Approved 9880c812` |
| `n8` | `asset_output` | Output gate | `succeeded` | `0 ms` | `Output asset 9880c812` |

- **Paused status:** `awaiting_human_approval` (`48.28 s`)
- **Final status after `POST /graph-runs/{id}/approve`:** **`succeeded`** (`48.29 s`)
