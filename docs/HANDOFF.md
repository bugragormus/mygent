# Handoff — MyGent (Local AI Creator Studio)

**Updated:** 2026-12-25  
**Phase Status:** **Phase 6.6A (Local Audio & Voice Engine Research & Architecture) COMPLETE** — awaiting explicit owner approval before Phase 6.6B.  
**Owner Decision:** **Phase 6.5B Video** is intentionally deferred (all research preserved under `docs/phase6/VIDEO_*.md`).  
**Branch / Remote:** `main` → `https://github.com/bugragormus/mygent.git`

## Recommended Audio Combination (`docs/phase6/AUDIO_DOWNLOAD_APPROVAL.md`)
- **Candidate A (Fast EN):** `mlx-community/Kokoro-82M-bf16` (`a71e4d38...`, **Apache-2.0**, **`0.305 GiB`**) — no native Turkish.
- **Candidate B (Expressive TR + EN + Cloning):** `ResembleAI/chatterbox` (`5bb1f6ee...`, **MIT**, **`~2.98 GiB`** `v3` pair) — **official native Turkish (`tr`) support** + authorized zero-shot cloning.
- **Combined download:** `~3.3 GiB` → **`~68.7 GiB` free disk remaining** (well above `25 GiB` reserve).
- **Runtime:** Isolated `audio-env/` (`mlx-audio`). Zero weights downloaded or dependencies modified in Phase 6.6A.
