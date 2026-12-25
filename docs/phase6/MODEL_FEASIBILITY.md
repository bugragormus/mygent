# Phase 6 — Model & Media Feasibility Study

**Date:** 2026-12-25  
**Target Hardware:** Apple M4 Pro, 24 GB unified memory (`84 Gi` free disk)

## P6.2 — PhotoAgent-UGC-Reward-7B-GGUF
- **Repo:** `prithivMLmods/PhotoAgent-UGC-Reward-7B-GGUF` (MIT, pinned SHA `d62a7a64...`)
- **Size:** `~5.16 GB` (Q4 GGUF + multimodal projector `mmproj`)
- **Runtime:** `llama-mtmd-cli` (`version 1.1.1 build 12977`) — **ALREADY INSTALLED locally**! No runtime installation needed.
- **Memory Estimate:** `~6–7.5 GB` unified memory on M4 Pro 24 GB — fits comfortably inside scheduler exclusivity.
- **Feasibility:** **HIGH (Recommended #1)** — ready to integrate immediately upon download approval.

## P6.3 — SeedVR2 3B (Enhancement / Upscaling)
- **Runtime:** `mflux-upscale-seedvr2` — **ALREADY INSTALLED locally** in `~/.local/bin/`.
- **Memory Estimate:** `~6–10 GB` depending on target resolution & tiling.
- **Feasibility:** **HIGH (Recommended #2)** — requires pinning the upstream Hugging Face repo revision and user download approval before fetching weights.

## P6.4 — Alternative Image Models
- **Z-Image Turbo Q6 (`mflux-community/z-image-turbo-mflux-q6`):** Apache-2.0, `7.87 GB`, SHA `d7afd595...`. Modest quality gain over installed Q4 (`5.50 GB`) at `+2.37 GB` disk and higher memory footprint. **Feasibility: MEDIUM (Optional).**
- **ChatR-Omni-Image-2.1-Uncensored-MLX-4bit (`VisualInference/ChatR-Omni-Image-2.1-Uncensored-MLX-4bit`):** `9.91 GB`, `license:other` (unverified commercial rights → **`research-only`, commercial export blocked**), SHA `2f02ad87...`. **Feasibility: LOW / Research-only.**

## P6.5 — Local Video Engine (Apple Silicon 24 GB)
- Large CUDA-only video DiTs (e.g., full HunyuanVideo/Wan2.1 FP16) exceed 24 GB unified memory or lack native Metal/MLX parity.
- Practical local path requires **heavily quantized small T2V/I2V models** (e.g., 1.3B–2B class at 4-bit/Q4, short 2–4s clips at 480p) or FFmpeg Ken-Burns/motion assembly from generated stills (`ffmpeg 9.1` already installed).
- **Status:** **DEFERRED pending model selection & download approval.** No fake video nodes added.

## P6.6 — Local Audio & Voice Engine
- **Already installed:** `eSpeak NG 1.52.0` + `ffmpeg 9.1` + macOS native `say`.
- Neural local TTS (e.g., Kokoro / Piper) is very lightweight (`< 0.5 GB`) and fits easily within 24 GB unified memory.
- Any voice cloning feature requires authorized reference material and explicit user consent.
- **Status:** **Ready to prototype with lightweight approved TTS runtime.**

## P6.7 — LoRA & Custom Model Engine
- **Already installed:** `mflux-lora-library` and `mflux-train` CLIs (`mflux 0.25.0`).
- **Strategy:** Prioritize **LoRA loading & inference** (low memory overhead) before LoRA training (high memory/thermal/time cost; requires explicit approval before running any training job).
- **Status:** **Tooling present; no training started without approval.**
