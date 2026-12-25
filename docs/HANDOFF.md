# Handoff — MyGent (Local AI Creator Studio)

**Updated:** 2026-12-25  
**Phase Status:** **Phase 6.5A (Video Feasibility & Image Engine Closure) COMPLETE** — awaiting explicit approval before Phase 6.5B video model download.  
**Branch / Remote:** `main` → `https://github.com/bugragormus/mygent.git`

## Latest Verified Highlights
- **M0 Image Engine Verification (`scripts/phase65a_verify_m0.py`):**
  - PhotoAgent 12-image matrix: **`12/12` valid `<answer>` parses**, repeatability `3/5 == 3/5` (`2.28s`), degraded `1–2/5` vs real Z-Image `3/5`.
  - SeedVR2 3B matrix: `512→1024` (`9.1–9.2s`), non-square `512×384→1024×768` (`6.8s`), API `768→1536` (`18.2s`, `parent_ids` preserved, `approved_reset=True`, `commercial_inherited=True`).
  - Real regeneration loop: `9f0f3378` → Qwen3 revise → `993dbb45` (`distinct_ids=True`).
- **Live Hardware:** Apple M4 Pro (20-core GPU, Metal 4), 24 GB unified memory, MLX `0.32.5`, Python `3.12.16`, FFmpeg `9.1`, `72 Gi / 460 Gi` free disk.
- **No video weights downloaded.** See `docs/phase6/VIDEO_DOWNLOAD_APPROVAL.md` for Option A (`Wan 2.1 T2V 1.3B`, Apache-2.0) vs Option B (`Wan 2.2 TI2V 5B Q4`, Apache-2.0).
