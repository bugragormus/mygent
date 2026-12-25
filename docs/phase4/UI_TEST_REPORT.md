# Phase 4 UI & Regression Test Report

**Date:** 2026-12-25

## Exact Verification Commands & Results
| Suite | Command | Result |
|---|---|---|
| Backend (`pytest`) | `cd backend && uv run pytest -v` | **`34 passed, 1 skipped, 1 warning in 3.69s`** *(includes new `GET /projects/{id}/assignments`)* |
| Swift Debug Build | `cd desktop && swift build` | **`Build complete! (2.85 sec)`** *(0 errors, 0 warnings)* |
| Swift Unit Tests | `cd desktop && swift test` | **`4 passed, 0 failed in 0.009s`** |
| Release `.app` Bundle | `./scripts/package_app.sh` | **`Build complete! (7.46 sec)`** → `dist/Local AI Creator Studio.app` (ad-hoc signed) |

## Swift Tests Executed
- `testDecodeModelRecordAndCommercialStatus` — PASS
- `testDecodeSystemInfoAndWorkflowEnvelope` — PASS
- `testDecodePhase4DTOsAndThemeTokens` (`WorkflowDefinitionRecord`, `ProjectAssignmentsRecord`, `AppAppearance`) — PASS
- `testLoopbackURLGuardRejectsRemoteHost` — PASS

## Limitations Explicitly Reported
- No automated XCUITest or headless SwiftUI snapshot test suite was run in this environment.
- VoiceOver and manual keyboard-only tab-order walkthrough require an interactive macOS desktop user session.
- Optional large models (`ChatR Omni`, `PhotoAgent UGC`, `SeedVR2`, `Z-Image Q6`) were not downloaded.
