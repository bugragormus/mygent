# Next Phase Roadmap (Remediation First)

> Do not start implementation until explicitly approved. This roadmap prioritizes fixing verified audit findings before adding v2 features.

## Phase 1 — Critical & High Correctness Fixes (P0)
1. **Fix `MfluxAdapter` Model Routing (`ARCH-01` — Critical):**
   - Map each `ModelRecord.architecture` explicitly to its CLI entrypoint and `--base-model` (`s3-dit-z-image-turbo` → `mflux-generate-z-image-turbo`, `flux2-klein-4b` → `mflux-generate-flux2` / `mflux-generate-flux2-edit`).
   - Explicitly reject unverified/unsupported architectures (`chatr-omni-2.1-mlx-4bit`) with `UNSUPPORTED_CAPABILITY` until verified.
2. **Enforce Commercial Export Gating in Export Flow (`SEC-01` — Critical):**
   - Add an explicit export check/warning for non-`allowed` assets on `Export PNG` and/or a dedicated `/assets/{id}/export?mode=commercial` endpoint enforcing HTTP `403`.
3. **Unify Single-Worker Lock Across All MLX Subprocesses (`ARCH-02` — High):**
   - Route `MlxLmPlanner` and `MlxVlmReviewer` through `Scheduler` so no two heavy MLX processes can ever overlap on 24 GB unified memory.
   - Convert `mlx_lm.generate` / `mlx_vlm.generate` calls to cancellable `Popen` loops (`ARCH-07`).

## Phase 2 — Resilience, Supply Chain & Test Hardening (P1)
4. **Workflow Restart Recovery & Cancel Race Fix (`ARCH-03`, `ARCH-04` — High):**
   - Recover `workflow_runs` left in `running` state on startup as `interrupted`.
   - Re-check `cancel_event.is_set()` right before final status write; remove dead `"__pending__"` fallback.
5. **Model Registry & Revision Pinning (`SEC-02`, `SEC-03` — High):**
   - Register `qwen3-4b-4bit` and `qwen2.5-vl-7b-4bit` in `default_model_registry()`.
   - Implement `POST /models/download` with HF revision pinning, disk admission check, progress events, and SHA-256 verification.
6. **Close Test Coverage Gaps (High):**
   - Add pytest tests for: `MfluxAdapter` command routing, `POST /workflows/{id}/cancel`, `409 WORKFLOW_BUSY`, `DELETE /assets|jobs|workflows`, `_extract_json_block`, SSE `/events`, and `flux2` edit API path.
   - Add Swift ViewModel unit tests + contract validation against FastAPI `/openapi.json`.

## Phase 3 — Daily-Use Polish & Core Product Gaps (P2)
7. **Embedded Backend Lifecycle & Keychain Token (`SEC-04` — Medium):**
   - Launch loopback FastAPI automatically from `CreatorStudioApp`, store/pass ephemeral session token without Terminal copy-paste, shut down cleanly on app quit.
8. **Targeted SSE Patching (`ARCH-05` — Medium):**
   - Patch `jobs`, `assets`, and `workflows` incrementally from SSE payloads instead of calling `refreshAll()` (6 endpoints) per event.
9. **True Multi-Shot Consistency & UI Controls:**
   - Pass character reference images to `MlxVlmReviewer` (`ARCH-06`) and decode `WorkflowRun.plan` in SwiftUI `Production` view.
   - Add TR/EN `Localizable.xcstrings`, keyboard shortcuts (`⌘↩`, `⌘R`), accessibility labels, delete confirmations, and Library search/filter.
10. **Decompose Large Files:**
    - Split `ContentView.swift` into per-screen views and `api/app.py` into route modules.

## Phase 4 — Optional Models & v2 Expansion (P3)
11. **SeedVR2 3B** upscale adapter (`mflux-upscale-seedvr2`) and **Z-Image Turbo Q6** benchmark comparison.
12. **M6 Distribution:** Bundle Python runtime strategy, app icon, Developer ID signing/notarization (when credentials provided), and clean-Mac offline test.
13. **v2 Features:** LoRA training (`mflux-train`), video/audio, node workflow editor, and campaign calendar.
