# Phase 6.6A — Audio Model Research (`M1`)

**Date:** 2026-12-25 · **Hardware:** Apple M4 Pro (20-core GPU, Metal 4), 24 GB unified memory, MLX `0.32.5`, Python `3.12.16`, FFmpeg `9.1`, `72 Gi` free disk  
**Owner decision recorded:** Phase 6.5B video implementation is intentionally **deferred**; all Phase 6.5A research preserved.  
**No audio model weights were downloaded or installed.**

## Primary-Source Findings (Verified via Hugging Face API & Upstream Docs)

| Model | Params | Turkish (`tr`) | English (`en`) | Voice Cloning | License | Exact Repo / Pinned SHA | Core Size |
|---|---|---|---|---|---|---|---|
| **Kokoro-82M** | 82M | **NO** (8 core langs) | **YES** (US/UK, 54+ presets) | NO | **Apache-2.0** (`allowed`) | `mlx-community/Kokoro-82M-bf16` @ `a71e4d38...` | **`0.305 GiB`** |
| **Chatterbox Multilingual** | ~0.5B T3 + S3Gen | **YES (`tr` native)** (23 langs) | **YES** | **YES** (cross-lingual) | **MIT** (`allowed`) | `ResembleAI/chatterbox` @ `5bb1f6ee...` | **`~2.98 GiB`** (`v3` pair) |
| **Qwen3-TTS 0.6B Base** | 0.6B | **NOT officially listed** (10 core langs) | **YES** | **YES** (~3s ref + text) | **Apache-2.0** (`allowed`) | `mlx-community/Qwen3-TTS-12Hz-0.6B-Base-bf16` @ `1eccf1cb...` | `1.708 GiB` |
| **Qwen3-TTS 1.7B Base** | 1.7B | **NOT officially listed** (10 core langs) | **YES** | **YES** (~3s ref + text) | **Apache-2.0** (`allowed`) | `mlx-community/Qwen3-TTS-12Hz-1.7B-Base-bf16` @ `a6eb4f68...` | `3.597 GiB` |
| **Dia 1.6B** | 1.6B | NO | YES (dialogue) | Limited | **Apache-2.0** (`allowed`) | `mlx-community/Dia-1.6B` @ `de4fa8c1...` | `6.002 GiB` |
| **KittenTTS nano 0.1** | ~15M | NO | YES | NO | **Apache-2.0** (`allowed`) | `KittenML/kitten-tts-nano-0.1` @ `7d99aae4...` | `0.022 GiB` (ONNX) |
| **OmniVoice** | Community | Unverified | YES | YES | Verify per repo | `Blaizzy/mlx-audio` ecosystem | Deferred |

## Runtime Ecosystem
- **`Blaizzy/mlx-audio`** (now maintained under `Neywa-Labs/mlx-audio`) provides a unified Apple Silicon MLX runtime covering Kokoro, Chatterbox, Qwen3-TTS, Dia, KittenTTS, and OmniVoice.
- All claims above are sourced from official Hugging Face API metadata and model cards; no local audio inference benchmarks exist yet.
