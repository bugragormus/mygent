# Handoff — MyGent (Local AI Creator Studio)

**Updated:** 2026-12-25  
**Current Milestone Completed:** **M3.1 — Model Hub 2.0** (waiting for approval to proceed to **M3.2 — Agent Studio** and/or any large model downloads)  
**Branch / Remote:** `main` → `https://github.com/bugragormus/mygent.git`  
**Hardware:** MacBook Pro (`Mac16,7`) · Apple M4 Pro (14-core) · 24 GB unified memory · macOS 27.2.1 (`arm64`) · **81 Gi / 460 Gi** free disk

## Completed Work
- **M0–M5:** Core backend, SQLite WAL, single-worker `mflux` + `mlx-lm` + `mlx-vlm`, native SwiftUI app, 10-image soak test, `FLUX.2 Klein 4B Q4` image-edit validation, local `.app` bundle.
- **Phase 2 (P0/P1 Remediation):** Architecture-specific routing, global `Scheduler.acquire_heavy_slot()`, cancellable LLM/VLM subprocesses, commercial export enforcement (`GET /assets/{id}/export?mode=internal|commercial`), workflow cancel race fix, restart recovery for `jobs` & `workflow_runs`, active models in registry, revision-pinned downloads & SHA-256 verification, real mixed-model API soak (`78.63 s`, swap delta `-16.0 MB`, no thermal warnings).
- **Phase 3 / M3.1 (Model Hub 2.0):**
  - Versioned **Model Adapter SDK v1.0** (`backend/src/studio/adapters/sdk.py`) with capability- and architecture-based discovery.
  - **Hugging Face Discovery** (`backend/src/studio/hub/discovery.py`) returning license, revision SHA, runtime, compatibility (`installed` / `supported` / `experimental` / `unsupported` / `unverified`), never assuming arbitrary repos are executable.
  - **Model Hub API endpoints:** `GET /hub/adapters`, `GET /hub/search`, `GET /models/status`, `POST /models/downloads/{id}/cancel`, `POST /models/downloads/{id}/resume`.
  - **Live upstream investigation:** `ChatR-Omni-Image-2.1-Uncensored-MLX-4bit` (`9.91 GB`, `license:other`), `PhotoAgent-UGC-Reward-7B-GGUF` (`Q4_K_M` `4.36 GB` + `mmproj-q8_0` `0.80 GB`, `license:mit`, requires `llama.cpp`), `SeedVR2 3B` (`mflux-upscale-seedvr2` CLI present).

## Verified Test Results
- **Backend:** `cd backend && uv run pytest -v` → **`26 passed, 1 skipped, 1 warning in 3.40s`**
  - Includes real SHA-256 integrity verification of cached `qwen3-4b-4bit` snapshot (0 bytes downloaded).
- **SwiftUI:** `cd desktop && swift test` → **`3 passed, 0 failed in 0.008s`** *(unchanged in M3.1)*.
- **Real Mixed-Model API Soak:** `78.63 s` (`Qwen3-4B` → `Z-Image Turbo Q4` ×2 → `Qwen2.5-VL-7B` ×2 → `FLUX.2 Klein 4B` edit), swap `-16.0 MB`, no thermal warnings.

## Evidence Paths
- `docs/phase2/IMPLEMENTATION_REPORT.md`
- `docs/phase2/REGRESSION_TESTS.md`
- `docs/phase2/REAL_WORKFLOW_RESULTS.md`
- `docs/phase2/RESOURCE_BENCHMARKS.md`
- `docs/phase2/REMAINING_ISSUES.md`
- `docs/KNOWN_ISSUES.md`
- `docs/LICENSES.md`
- `docs/BENCHMARKS.md`
- `docs/STATUS.md`

## Recommended Next Actions
1. **Await approval** for any large model download (`ChatR` 9.91 GB `license:other` research-only, `PhotoAgent` 5.16 GB + `llama.cpp`, or `SeedVR2 3B`).
2. Proceed to **M3.2 — Agent Studio** (persistent configurable agents CRUD + default templates + SwiftUI screen, all routed through the global resource scheduler).
3. Continue sequentially through **M3.3 → M3.4 → M3.5 → M3.6 → M3.7** (30-min sustained soak test).
