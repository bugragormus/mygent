# Phase 6.7A — Character Engine Baseline Audit (`M0–M2`)

**Date:** 2026-12-25 · **Baseline Commit:** `bf439897804c940b24536327c5c88b99f70c2115`  
**Hardware:** Apple M4 Pro (20-core GPU, Metal 4), 24 GB unified memory, **`68 Gi / 460 Gi` free disk**, swap `5061.81 MB / 6144.00 MB`  
**Installed Runtimes:** `mflux 0.25.0`, `mlx 0.32.5` (mflux env) / `0.33.0` (audio env), `mlx-audio 0.6.13`, `llama.cpp 1.1.1`, `ffmpeg 9.1`

## Owner Audio Acceptance Recorded (`USER-VERIFIED`)
- **Audio Studio visual UI:** **`USER-VERIFIED`** (owner manual approval).
- **Audio listening samples (`outputs/audio-verification/`):** **`USER-VERIFIED`** (owner manual approval).
- Note: Owner approval does **not** substitute for automated GUI/VoiceOver testing or the open **Phase 6.9** verification backlog.

## Existing Character Reference Forwarding Matrix (`M2`)
| Stage | Receives Reference Images? | Source Evidence | Status |
|---|---|---|---|
| **Planner (`Qwen3-4B`)** | Text description only (`appearance`, `style`) | `roles.py`, `graph_executor.py` | **WORKING** |
| **Image Generator (`Z-Image Turbo Q4`)** | NO (prompt only; no IP-Adapter) | `mflux.py` | **UNSUPPORTED** |
| **Image Editor (`FLUX.2 Klein 4B Q4`)** | YES (`--image-paths`, **multi-reference CLI verified!**) | `mflux-generate-flux2-edit --help` | **WORKING (single via API; multi-ref ready)** |
| **Visual Reviewer (`Qwen2.5-VL-7B`)** | YES (`reference_image_paths` up to 2) | `graph_executor.py` | **WORKING** |
| **Voice Assignment** | YES (`voice_profiles.character_id`, language-matched) | `audio_store.py`, `service.py` | **WORKING** |
| **LoRA Loading (`mflux`)** | CLI installed (`--lora`, `--lora-paths`, `--lora-scales`, `--bake-lora`) | `mflux-generate-flux2-edit --help` | **READY (no backend API yet)** |
| **LoRA Training (`mflux-train`)** | CLI + adapters installed (`z_image`, `flux2_base`, `flux2_edit`) | `mflux/models/*/training_adapter/` | **READY (awaiting approval)** |
