# Handoff — MyGent (Local AI Creator Studio)

**Updated:** 2026-12-25  
**Phase Status:** **Phase 6.4A (Alternative & Uncensored Model Research) COMPLETE** — zero downloads, zero runtime changes. Awaiting owner selection (**A / B / C / D**) before Phase 6.4B.  
**Branch / Remote:** `main` → `https://github.com/bugragormus/mygent.git`

## Phase 6.4A Approval Summary (`61.00 GiB` free, `30 GiB` min reserve)
- **Option A (Recommended):** `mlx-community/Qwen3-8B-4bit` (`545dc4251c`, `4.306 GiB`, `apache-2.0`, existing `mlx-lm`) → **`56.69 GiB` free**.
- **Option B (Optional):** `mflux-community/z-image-turbo-mflux-q6` (`d7afd5957d`, `7.867 GiB`, `apache-2.0`, existing `mflux`) → **`53.13 GiB` free**.
- **Option C (Experimental Research-Only):** `VisualInference/ChatR-Omni-Image-2.1-Uncensored-MLX-4bit` (`2f02ad877d`, `9.909 GiB`, `license: other`, `qwen_image_21` unverified) → **`51.09 GiB` free**; commercial export must stay **`403`**.
- **Option D:** Defer all additional models.

## Baseline Preserved
- Backend pytest: `72 passed, 1 skipped, 1 warning` · Swift tests: `5 passed, 0 failed` · Release app: `RELEASE_OK`
- Reference-first `Mila` character architecture intact; longer LoRA training remains `DEFERRED_BY_OWNER`.
