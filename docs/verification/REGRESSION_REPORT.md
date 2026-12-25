# Phase 5.1 — Regression Test Report (V8)

**Date:** 2026-12-25  
**Commit:** `f0fb064`

## Backend Test Suite
Command: `cd backend && uv run pytest -v`  
Result: **`43 passed, 1 skipped, 1 warning in 5.32s`**

- `test_agent_studio.py`: 3 passed
- `test_character_engine.py`: 1 passed
- `test_core.py`: 8 passed, 1 skipped (`test_real_mflux_worker_smoke` — covered separately by real hardware runs)
- `test_model_hub.py`: 4 passed
- `test_phase2_remediation.py`: 10 passed
- `test_phase51_verification.py`: 4 passed
- `test_projects_workflows.py`: 2 passed
- `test_quality_engine.py`: 2 passed
- `test_visual_workflows.py`: 5 passed
- `test_workflows.py`: 4 passed
- Warning: `StarletteDeprecationWarning` (`httpx` in `TestClient`; non-blocking).

## Swift Build & Test Suite
Command: `cd desktop && swift build && swift test`  
- Build: **`Build complete! (3.58 sec)`**
- Tests: **`5 passed, 0 failed in 0.010s`**

## Release Packaging
Command: `./scripts/package_app.sh`  
Result: **`Build complete! (10.27 sec)`** → `dist/Local AI Creator Studio.app` (ad-hoc signed).
