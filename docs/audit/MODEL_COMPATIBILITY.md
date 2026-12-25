# Model Compatibility & Licensing Audit

**Audit Date:** 2026-12-25  
**Installed Tool Versions (verified via `uv tool list`):**
- `mflux` `v0.25.0` (uses `mlx 0.32.5`, `mlx-metal 0.32.5`)
- `mlx-lm` `v0.32.2` (uses `mlx 0.33.0`, `mlx-metal 0.33.0`)
- `mlx-vlm` `v0.8.6` (uses `mlx 0.33.0`, `mlx-metal 0.33.0`)
- `llama.cpp`: **Not installed**
- `ComfyUI`: **Not installed**

> Note on MLX version drift: `mflux` bundles `mlx 0.32.5` while `mlx-lm`/`mlx-vlm` bundle `mlx 0.33.0`. Because each runs inside an isolated `uv` tool environment, there is no runtime import conflict today.

## Model Matrix
| Model ID | Hugging Face Repo | Pinned SHA (in DB) | Runtime | Capabilities | Disk Size | License | Commercial Status | Actual Inference Status |
|---|---|---|---|---|---|---|---|---|
| `z-image-turbo-q4` | `mflux-community/z-image-turbo-mflux-q4` | `f427e257...` | `mflux 0.25.0` | `text-to-image` | **5.50 GB** *(HF API)* | Apache-2.0 | `allowed` | **VERIFIED** (M1 512/768/1024, M2 API smoke, M5 10-image soak) |
| `z-image-turbo-q6` | `mflux-community/z-image-turbo-mflux-q6` | `d7afd595...` | `mflux 0.25.0` | `text-to-image` | **7.87 GB** *(HF API)* | Apache-2.0 | `allowed` | **NOT DOWNLOADED / UNTESTED** |
| `flux2-klein-4b-q4` | `mflux-community/flux2-klein-4b-mflux-q4` | `794cd159...` | `mflux 0.25.0` | `text-to-image`, `image-edit` | **4.30 GB** *(HF API)* | Apache-2.0 | `allowed` | **EDIT VERIFIED** (CLI smoke `33.57 s`, `5.68 GB` peak MLX). **TEXT-TO-IMAGE BROKEN** in `MfluxAdapter` (uses `z-image-turbo` CLI!). |
| `qwen3-4b-4bit` | `mlx-community/Qwen3-4B-4bit` | `4dcb3d10...` *(not in DB `models` table!)* | `mlx-lm 0.32.2` | `planning` (LLM) | **2.12 GB** *(HF API)* | Apache-2.0 | `allowed` | **VERIFIED** (`84.03 tok/s`, `2.552 GB` peak, valid 3-shot JSON) |
| `qwen2.5-vl-7b-4bit` | `mlx-community/Qwen2.5-VL-7B-Instruct-4bit` | `fdcc572e...` *(not in DB `models` table!)* | `mlx-vlm 0.8.6` | `vision-review` (VLM) | **5.27 GB** *(HF API)* | Apache-2.0 | `allowed` | **VERIFIED** (valid JSON `Review` on real M1 mug PNG) |
| `chatr-omni-2.1-mlx-4bit` | `VisualInference/ChatR-Omni-Image-2.1-Uncensored-MLX-4bit` | `unpinned` | `mflux` (unverified) | `text-to-image`, `image-edit` | ~10.6 GB *(web summary)* | Unverified | `unknown` (`research-only`) | **NOT DOWNLOADED / UNTESTED**; commercial export blocked HTTP `403`. **CLI routing broken** if executed. |
| `PhotoAgent-UGC-Reward-7B-GGUF` | `prithivMLmods/PhotoAgent-UGC-Reward-7B-GGUF` | Not registered | `llama.cpp` (`llama-mtmd-cli`) | `reward-scoring` | `Q4_K_M` ~4.68 GB + `mmproj-q8_0` ~0.86 GB *(web summary)* | MIT (base: Qwen2.5-VL-7B) | `unknown` | **NOT INSTALLED / DEFERRED** (ADR-004) |
| `SeedVR2 3B` | Not registered | Not registered | `mflux-upscale-seedvr2` (CLI present) | `upscale` | Unmeasured | Unverified | `unknown` | **NOT INSTALLED / NOT INTEGRATED** |

## Critical & High Model Integration Findings
1. **[CRITICAL] `MfluxAdapter` Hardcoded CLI Dispatch (`backend/src/studio/adapters/mflux.py:67-80`):**
   - `is_edit = source_image_path is not None` selects `mflux-generate-flux2-edit` vs `mflux-generate-z-image-turbo`.
   - Selecting `flux2-klein-4b-q4` for text-to-image (no source image) runs `mflux-generate-z-image-turbo --base-model z-image-turbo --model mflux-community/flux2-klein-4b-mflux-q4`, which is invalid.
   - Selecting `chatr-omni-2.1-mlx-4bit` does the same.
2. **[HIGH] Unpinned Revisions at Runtime (`mflux.py:84`, `mlx_agents.py:86,184`):**
   - `ModelRecord.revision` is stored in SQLite, never passed to Hugging Face / CLI downloaders. Upstream repo updates can silently change weights.
3. **[HIGH] Missing Model Registry Entries for Active LLM/VLM Models (`repository.py:35-92`):**
   - `qwen3-4b-4bit` and `qwen2.5-vl-7b-4bit` are hardcoded in `mlx_agents.py:14-15` rather than registered in the `models` SQLite table, so they do not appear in the **Models** screen or license audit queries.
4. **[MEDIUM] No Hugging Face Download Manager or Checksum Verification:**
   - Downloads happen implicitly inside CLI subprocesses on first inference; no `POST /models/download`, progress tracking, SHA-256 verification, or pre-download disk admission check exists.
5. **[MEDIUM] Mocked vs Real Functionality Audit:**
   - **Real:** Z-Image Turbo Q4 generation (CLI & API), FLUX.2 Klein 4B Q4 edit (CLI verified), Qwen3-4B planning (CLI verified), Qwen2.5-VL-7B review (CLI verified).
   - **Mocked (strictly in tests):** `MockAdapter` is used only when `worker_mode == "mock"` (pytest suite). Production default is `worker_mode = "mflux"`.
   - **Rule-based fallback:** `RuleBasedPlanner` and `ManualFallbackReviewer` run when `STUDIO_AGENT_MODE=rule` (the default in `config.py:36`, overridden to `mlx` in `scripts/dev.sh:5`).
