# Phase 6.7D — Acceptance Report

## Separate Acceptance Gates

| Gate | Status | Evidence |
|---|---|---|
| **Gate A — Technical Training** | **PARTIAL (Stopped safely at step 11/96)** | `12 train / 2 val / 2 held_out_eval` dataset snapshot **`v17`** ready; 96-step run hit `+4096 MB` swap guardrail (`+4432.38 MB`, `rc=-15`, `95.31s`, `ckpts=0`). Did NOT auto-retry. Verified 16-step Phase 6.7C.2 LoRA remains available. |
| **Gate B — Resource Safety** | **PASS** | `55.53 GiB` min free disk (`>= 30 GiB`), clean `SIGTERM` stop, **`ZERO_ORPHANS`**, zero unapproved downloads, root cause of Phase 6.7C.2 disk drop verified as macOS swapfiles (`outputs/` = `6.3 MB`). |
| **Gate C — Character Quality** | **OWNER_REVIEW_REQUIRED (Experimental)** | 4-way ceramic coffee mug comparison generated with `flux2-klein-4b-q4` (`prompt_only`, `single_ref`, `lora16_0.6`, `lora16+ref_0.6`) and saved to `outputs/phase67d/owner-review/index.html`. No biometric identity claims made. |
| **Gate D — Product Integration** | **PASS (Automated / Local)** | Character `Mila`, immutable dataset snapshot `v17`, 12 real `Qwen2.5-VL` captions, hardened LoRA Registry, `DatasetTrainingStudioView.swift`, live `GET /training/readiness`, combined `LoRA + Ref` inference (`14.69s`) all verified. |
| **Gate E — Autonomous Production** | **PARTIAL** | Real `LoRA16 + Ref` ceramic coffee mug generation verified (`14.69s`, MAE vs prompt-only `64.5094`). Combined `tpl-character-ugc-campaign` workflow with full 96-step adapter awaits owner decision on training budget. |
| **Gate F — Security** | **PASS** | Hardened `safetensors_validator.py`, SHA-256 tamper detection, real PNG/JPEG header dimensions, cross-split duplicate rejection, restrictive license defaults (`69 passed, 1 skipped`). |
| **Gate G — Owner Acceptance** | **OWNER_REVIEW_REQUIRED** | Local review pack ready at `outputs/phase67d/owner-review/index.html` & `dataset_contact_sheet.html`. |

## 4-Way Ceramic Coffee Mug Comparison (`seed=8601`, `512×512`, `4 steps`)
| Case | Latency (s) | Ref Count | LoRA Scale | RGB MAE vs Prompt-Only | Changed Pixels (%) |
|---|---:|---:|---:|---:|---:|
| `prompt_only` | 10.20 | 0 | — | — | — |
| `single_ref` | 16.11 | 1 | — | **64.5287** | **99.34%** |
| `lora16_0.6` | 9.78 | 0 | `0.6` | **1.7908** | **87.13%** |
| `lora16_plus_ref_0.6` | 14.69 | 1 | `0.6` | **64.5094** | **99.29%** |

> **Key takeaway:** On 24 GB Apple M4 Pro, **FLUX.2 reference conditioning (`single_ref` / `lora+ref`)** drives dramatically stronger scene/subject anchoring than a 16-step rank-4 LoRA alone (`MAE 64.5` vs `1.8`), while keeping swap pressure low.

## Recommended Next Action (Owner Decision Required)
1. **Option 1 (Recommended for 24 GB M4 Pro):** Standardize character production on **multi-reference FLUX.2 Klein 4B** (`ref_01` anchor + optional LoRA) — zero extra training swap risk.
2. **Option 2:** Explicitly approve a higher swap budget (e.g. `+8 GiB` ceiling) with checkpointing every **`16` steps** after rebooting/clearing idle macOS swap (`7.5 GiB` baseline swap was already high before Phase 6.7D started!).
