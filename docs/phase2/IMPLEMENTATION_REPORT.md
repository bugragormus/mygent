# Phase 2 Implementation Report (P0 & P1 Remediation)

**Date:** 2026-12-25  
**Base Commit:** `3c27763`  
**Implementation Checkpoint:** `200aaff`  
**Hardware:** MacBook Pro (`Mac16,7`) · Apple M4 Pro (14-core) · 24 GB unified memory · macOS 27.2.1 (`arm64`)

## Scope Completed
All 10 required P0/P1 remediation items from `docs/audit/` were implemented incrementally without redesigning the app, adding video/LoRA/experimental models, or downloading any additional large models.

## Mapping: Audit Findings → Implemented Fixes

| Audit ID / Requirement | Fix Implemented | Primary Files |
|---|---|---|
| **ARCH-01 (Critical):** Model-to-CLI routing bug | Added explicit `ARCHITECTURE_ROUTES` dispatch table (`s3-dit-z-image-turbo` → `mflux-generate-z-image-turbo`, `flux2-klein-4b` → `mflux-generate-flux2` / `mflux-generate-flux2-edit`). Unverified architectures (`chatr-omni-2.1-mlx-4bit`) now fail explicitly with `UNSUPPORTED_ARCHITECTURE`. | `backend/src/studio/adapters/routing.py`, `backend/src/studio/adapters/mflux.py` |
| **SEC-01 (Critical):** Commercial export bypass | Added `GET /assets/{id}/export?mode=internal\|commercial` enforcing HTTP `403 COMMERCIAL_EXPORT_BLOCKED` for `mode=commercial` on non-`allowed` assets while preserving internal previews (`GET /assets/{id}/file` with `X-Commercial-Status` / `X-Synthetic-Label` headers). Updated SwiftUI Inspector to separate `Internal Export` and `Commercial Export` with explicit warning banner. | `backend/src/studio/api/app.py`, `desktop/Sources/CreatorStudioApp/{APIClient,StudioViewModel,ContentView}.swift` |
| **ARCH-02 (High):** Global resource lock | Added `Scheduler.acquire_heavy_slot()` (`threading.Lock` with cancellation check) shared by `MfluxAdapter`, `MlxLmPlanner`, and `MlxVlmReviewer`. Exposed `active_resource_owner` on `GET /system`. | `backend/src/studio/scheduler/runner.py`, `backend/src/studio/api/app.py` |
| **ARCH-07 (Medium/High):** Cancellable LLM/VLM subprocesses | Replaced blocking `subprocess.run()` with `run_cancellable_cli()` (`Popen`, `shell=False`, `terminate → kill`, timeout, stderr capture) in both `MlxLmPlanner` and `MlxVlmReviewer`. | `backend/src/studio/adapters/mlx_agents.py` |
| **ARCH-03 & ARCH-04 (High):** Restart recovery & cancel race | `recover_interrupted_jobs()` now marks both `running` `jobs` and `running`/`planned` `workflow_runs` as `interrupted`. `Repository.update_workflow_run()` prevents terminal `cancelled` workflows from reverting. Removed dead `"__pending__"` fallback. Replaced `assert asset is not None` with explicit failure. | `backend/src/studio/storage/repository.py`, `backend/src/studio/workflows/engine.py`, `backend/src/studio/api/app.py` |
| **Registry completeness (#6):** Missing active LLM/VLM models | Registered `qwen3-4b-4bit` (`4dcb3d10...`) and `qwen2.5-vl-7b-4bit` (`fdcc572e...`) in `default_model_registry()`. | `backend/src/studio/storage/repository.py` |
| **SEC-02 & SEC-03 (High):** Revision pinning & downloads | Added SQLite migration v2 (`model_downloads`), `ModelDownloadManager` (`POST /models/download`, `GET /models/downloads`, `GET /models/downloads/{id}`) refusing `unpinned` revisions, enforcing disk admission (`507 DISK_FULL`), computing deterministic SHA-256 snapshot manifests, and emitting SSE progress. Runtime adapters now resolve exact pinned local snapshots (`pinned_local: true`). | `backend/src/studio/storage/db.py`, `backend/src/studio/storage/downloads.py`, `backend/src/studio/adapters/routing.py` |
| **SEC-05 (#8):** Model-specific constraints | Enforced `max_width`, `max_height`, and `max_steps` per architecture in both `Scheduler.check_admission()` and `MfluxAdapter.build_command()` (`CONSTRAINT_EXCEEDED`). | `backend/src/studio/adapters/routing.py`, `backend/src/studio/scheduler/runner.py` |
| **SEC-06 & ARCH-12 (#9):** Silent errors | Logged and published `security_warning` event on `PathSecurityError` in `DELETE /assets/{id}` instead of silent `pass`. Fixed `APIClient.streamEvents()` to read HTTP error body on non-200 SSE responses. | `backend/src/studio/api/app.py`, `desktop/Sources/CreatorStudioApp/APIClient.swift` |
| **Test coverage (#10):** Audit gaps | Added `backend/tests/test_phase2_remediation.py` (10 tests) and expanded `APIDecodingTests.swift` (`testDecodeSystemInfoAndWorkflowEnvelope`). | `backend/tests/test_phase2_remediation.py`, `desktop/Tests/CreatorStudioAppTests/APIDecodingTests.swift` |

## Acceptance Criteria Verification
- No overlapping heavy inference processes: **PASS** (verified by `test_global_resource_lock_prevents_overlap` and mixed soak).
- Correct runtime and architecture routing: **PASS** (`test_mflux_adapter_routes_every_architecture_explicitly` + real FLUX.2 edit API run).
- Unsupported models fail explicitly: **PASS** (`UNSUPPORTED_ARCHITECTURE` for ChatR, `UNSUPPORTED_CAPABILITY` for Z-Image edit).
- Cancelled workflows cannot revert: **PASS** (`test_cancelled_workflow_cannot_revert_and_busy_returns_409`).
- Interrupted workflows recover after restart: **PASS** (`test_restart_recovery_recovers_jobs_and_workflows`).
- Real end-to-end FLUX.2 edit via backend API: **PASS** (`15.18 s`, `parent_ids` preserved, `pinned_local: true`).
- Real multi-agent campaign via backend API: **PASS** (`63.37 s`, `Qwen3-4B` → `Z-Image Turbo Q4` ×2 → `Qwen2.5-VL-7B` ×2).
- Mixed-model soak with memory/swap/latency/thermal telemetry: **PASS** (`78.63 s`, swap delta `-16.0 MB`, no thermal warnings).
- Commercial export policy enforced across actual export flow: **PASS** (`200` allowed, `200` internal, `403` unknown commercial).
- All regression tests passing: **PASS** (Python `22 passed, 1 skipped`, Swift `3 passed`).
