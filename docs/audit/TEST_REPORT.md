# Test Report & Coverage Audit

**Audit Date:** 2026-12-25  
All results below were executed and verified directly during this audit session.

## 1. Executed Test Commands & Results

### Backend (`cd backend && uv run pytest -v`)
- **Result:** **`12 passed, 1 skipped, 1 warning in 1.48s`**
- **Python / Pytest:** CPython `3.12.16`, pytest `9.2.0`
- Passing tests:
  - `test_core.py::test_path_traversal_blocked` — PASS
  - `test_core.py::test_generation_request_validation` — PASS
  - `test_core.py::test_restart_recovery_marks_running_as_interrupted` — PASS
  - `test_core.py::test_api_auth_required_and_health_public` — PASS
  - `test_core.py::test_generate_approve_and_commercial_gate` — PASS
  - `test_core.py::test_cancel_running_job` — PASS
  - `test_core.py::test_admission_model_unavailable_and_disk_full` — PASS
  - `test_core.py::test_character_creation_and_listing` — PASS
  - `test_workflows.py::test_planner_injects_character_and_mitigates_smartphone_trap` — PASS
  - `test_workflows.py::test_workflow_three_shots_manual_fallback` — PASS
  - `test_workflows.py::test_workflow_retry_cap_is_bounded_to_two` — PASS
  - `test_workflows.py::test_workflow_reviewer_error_never_auto_approves` — PASS
- Skipped (opt-in):
  - `test_core.py::test_real_mflux_worker_smoke` *(requires `STUDIO_RUN_REAL_MODEL_TESTS=1`; previously passed in `23.32s` during M2)*
- Warning:
  - `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.`

### SwiftUI Desktop (`cd desktop && swift test`)
- **Result:** **`2 executed, 0 failures in 0.005s`** (build `0.36s`)
- Passing tests:
  - `APIDecodingTests.testDecodeModelRecordAndCommercialStatus` — PASS
  - `APIDecodingTests.testLoopbackURLGuardRejectsRemoteHost` — PASS

### Prior Real-Hardware Integration Runs (Artifacts Verified in `outputs/benchmarks/`)
- `scripts/benchmark_zimage.py`: `smoke_512x512`, `bench_512x512` (×3), `bench_768x768` (×3), `bench_1024x1024` (×3) — all `returncode: 0`
- `scripts/soak_m5.py`: `m5_soak_summary.json` — `10/10 succeeded, 0 failed`, `218.35s`
- `mflux-generate-flux2-edit` CLI: `flux2_edit_smoke.metadata.json` — `33.57s`, `flux2_edit_smoke.png` (`282,333 B`)

## 2. Significant Test Coverage Gaps (Severity: High)
The following implemented paths have **zero automated tests**:
1. **`POST /workflows/{id}/cancel`** and cancellation mid-generation/mid-review.
2. **`409 WORKFLOW_BUSY`** concurrent workflow guard.
3. **`DELETE /assets/{id}`** (including disk file removal), **`DELETE /jobs/{id}`**, **`DELETE /workflows/{id}`**.
4. **`MfluxAdapter` command construction** for `flux2-klein-4b-q4` text-to-image vs image-edit (which is why **ARCH-01 Critical bug** shipped undetected!).
5. **`MlxLmPlanner` & `MlxVlmReviewer`** JSON extraction (`_extract_json_block`) and malformed-output fallback handling.
6. **SSE `/events`** streaming endpoint behavior and disconnect cleanup.
7. **Swift `StudioViewModel`** state transitions (double-click guard, polling lifecycle, error display, thumbnail cache cleanup on delete).
8. **Backend API contract test** ensuring Swift `Codable` DTOs match live FastAPI `/openapi.json`.
9. **Crash/SIGKILL recovery** while a real `mflux` subprocess is running (including verifying `workflow_runs` recovery).
10. **End-to-end automated SwiftUI UI smoke test** (XCUITest).
