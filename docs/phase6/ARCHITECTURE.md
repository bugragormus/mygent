# Phase 6 — Architecture (`P6.0–P6.1`)

**Date:** 2026-12-25  
**Target Hardware:** Apple M4 Pro, 24 GB unified memory, macOS 27.2.1 (`arm64`)  
**Disk Free at Probe:** `84 Gi / 460 Gi` (`81%` used)

## Runtime Discovery & Adapter SDK (`P6.1`)
`backend/src/studio/adapters/sdk.py` now provides live `discover_local_runtimes()` probing across all local MLX, mflux, llama.cpp, enhancement, LoRA, and media binaries, exposed through `GET /hub/runtimes` (bearer-auth protected, loopback only).

### Live Detected Runtimes
| Runtime ID | Binary | Status | Notes |
|---|---|---|---|
| `mflux-z-image-turbo` | `mflux-generate-z-image-turbo` | **INSTALLED** | Verified production generator |
| `mflux-flux2-edit` | `mflux-generate-flux2-edit` | **INSTALLED** | Verified image editing & ref conditioning |
| `mflux-seedvr2` | `mflux-upscale-seedvr2` | **INSTALLED** | Ready for SeedVR2 3B weights (approval required) |
| `mflux-lora` | `mflux-lora-library` | **INSTALLED** | Ready for LoRA adapter inspection |
| `mflux-train` | `mflux-train` | **INSTALLED** | Ready for LoRA training (approval required) |
| `mlx-lm` | `mlx_lm.generate` | **INSTALLED** | Verified Qwen3-4B planner / prompt reviser |
| `mlx-vlm` | `mlx_vlm.generate` | **INSTALLED** | Verified Qwen2.5-VL-7B reviewer |
| `llama-cpp` | `llama-cli` | **INSTALLED** | `version 1.1.1 (build 12977)` arm64 |
| `llama-cpp-mtmd` | `llama-mtmd-cli` | **INSTALLED** | `version 1.1.1 (build 12977)` — PhotoAgent-UGC-Reward ready |
| `ffmpeg` | `ffmpeg` | **INSTALLED** | `ffmpeg 9.1` local media pipeline |
| `espeak-ng` | `espeak-ng` | **INSTALLED** | `eSpeak NG 1.52.0` lightweight local TTS |

## Safety & Isolation Guarantees
- All heavy inference continues to serialize through `Scheduler.acquire_heavy_slot()`.
- No cloud inference fallback.
- Model weights stay strictly outside Git with pinned revisions and SHA-256 verification.
- Commercial export gate (`403`) remains strictly enforced for non-`allowed` models.
