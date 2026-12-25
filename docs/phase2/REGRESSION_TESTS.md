# Phase 2 Regression Tests

**Date:** 2026-12-25

## Backend (`cd backend && uv run pytest -v`)
- **Result:** **`22 passed, 1 skipped, 1 warning in 2.42s`**
- **Skipped:** `test_real_mflux_worker_smoke` (opt-in via `STUDIO_RUN_REAL_MODEL_TESTS=1`; real inference covered by `scripts/phase2_mixed_soak.py`).
- **Warning:** `StarletteDeprecationWarning` (testclient recommends `httpx2`; non-blocking).

| Test File | Tests | Status |
|---|---|---|
| `tests/test_core.py` | 8 core unit/integration tests + 1 opt-in real worker smoke | **8 PASS, 1 SKIP** |
| `tests/test_workflows.py` | 4 deterministic workflow & bounded retry tests | **4 PASS** |
| `tests/test_phase2_remediation.py` | 10 P0/P1 remediation tests (registry, routing, constraints, global lock, cancellable CLI, restart recovery for jobs+workflows, cancel race + `409 WORKFLOW_BUSY`, deletes, pinned download validation + checksum, JSON block extraction) | **10 PASS** |

## SwiftUI (`cd desktop && swift build && swift test`)
- **Build:** `Build complete! (1.85 sec)` (0 errors, 0 warnings)
- **Tests:** **`3 passed, 0 failed in 0.008s`**
  - `testDecodeModelRecordAndCommercialStatus` — PASS
  - `testDecodeSystemInfoAndWorkflowEnvelope` — PASS
  - `testLoopbackURLGuardRejectsRemoteHost` — PASS

## Gaps Remaining
- Automated Swift ViewModel state/UI interaction tests (XCUITest) are not yet added.
- Live `POST /models/download` test against Hugging Face network was intentionally avoided per the no-new-large-downloads rule (validation, checksum, and disk admission are unit-tested).
