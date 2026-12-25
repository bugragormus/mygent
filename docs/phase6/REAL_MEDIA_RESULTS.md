# Phase 6 — Resource Benchmarks & Real Media Results (`M6`)

**Date:** 2026-12-25 · **Hardware:** Apple M4 Pro, 24 GB unified memory, macOS 27.2.1 (`arm64`)  
**Disk Free After Both Downloads:** `72 Gi / 460 Gi` (`84%` used)

| Operation | Model / Runtime | Latency | Result |
|---|---|---|---|
| Planning | `Qwen3-4B-4bit` (`mlx-lm`) | `3.55 s` | `1 shot` planned |
| Generation (`512×512`) | `Z-Image Turbo Q4` (`mflux`) | `21.62 s` | `27046825` |
| General QA | `Qwen2.5-VL-7B-4bit` (`mlx-vlm`) | `9.09 s` | `pass` |
| Aesthetic Reward (smoke) | `PhotoAgent-UGC-Reward-7B-GGUF` (`llama-mtmd-cli`) | `9.15 s` | `<answer>2</answer>` |
| Aesthetic Reward (real UGC) | `PhotoAgent-UGC-Reward-7B-GGUF` (`llama-mtmd-cli`) | `4.26 s` | `3/5 (ok_answer_tag)` |
| Super-Resolution (`512→1024`) | `SeedVR2 3B` Q4 low-ram (`mflux-upscale-seedvr2`) | `9.10 s` | `9880c812` (`512×512 → 1024×1024`) |
| Full 5-Model Unified Pipeline | `tpl-ugc-production-enhanced` | **`48.29 s`** | **`succeeded`** after human approval |

Note: Per user instruction, the previously stopped 60-minute soak benchmark was **not** silently restarted.
