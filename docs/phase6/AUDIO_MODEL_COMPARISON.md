# Phase 6.6A — Audio Model Comparison & Selection (`M2`)

## Recommended Minimal Combination (Zero Overlap, Full TR + EN Coverage)

### Candidate A — Fast Lightweight English Narration: **Kokoro-82M (`bf16`)**
- **Repo:** `mlx-community/Kokoro-82M-bf16` (`a71e4d38...`) · **Apache-2.0** · **`0.305 GiB`**
- **Why:** Tiny footprint, 54+ English presets, fast local synthesis via `mlx-audio`, ideal for rapid EN ad drafts.
- **Limitation:** **No native Turkish (`tr`) support** and no zero-shot voice cloning.

### Candidate B — Expressive Turkish + English & Authorized Voice Cloning: **Chatterbox Multilingual (`v3`)**
- **Repo:** `ResembleAI/chatterbox` (`5bb1f6ee...`) · **MIT** · **`~2.98 GiB`** (`t3_mtl23ls_v3.safetensors` + `s3gen_v3.safetensors` subset)
- **Why:** **Official native Turkish (`tr`) support** among 23 languages, expressive synthesis, and **cross-lingual zero-shot voice cloning** from authorized reference audio.
- **Limitation:** Heavier than Kokoro (~3 GiB weights + ~5–7 GB runtime RAM estimate); verify exact MLX loader artifact compatibility in Phase 6.6B before running full batches.

### Candidate C — Deferred: **Qwen3-TTS 0.6B / 1.7B**, **Dia 1.6B**, **KittenTTS**, **OmniVoice**
- **Qwen3-TTS:** Officially covers 10 languages — Turkish (`tr`) is **not** officially listed, so it does not replace Chatterbox Multilingual for TR campaigns.
- **Dia 1.6B:** `6.002 GiB`, English multi-speaker dialogue only — defer until dialogue workflows are requested.
- **Total Approved Target (A + B):** **`~3.3 GiB`** download → **`~68.7 GiB` free disk remaining**.
