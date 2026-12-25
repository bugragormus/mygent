# Phase 5.1 — Application Lifecycle & Reliability Verification (V6)

**Status:** **VERIFIED** (isolated test DB; production DB untouched)

## Verified Behaviors
| Criterion | Evidence | Result |
|---|---|---|
| Restart recovery marks running jobs as `interrupted` | `test_core.py::test_restart_recovery_marks_running_as_interrupted` | PASSED |
| Restart recovery recovers both jobs and workflows | `test_phase2_remediation.py::test_restart_recovery_recovers_jobs_and_workflows` | PASSED |
| Restart recovery of `graph_runs` & human approval | `test_visual_workflows.py::test_graph_restart_recovery_and_human_approval` | PASSED |
| Cancelled workflow cannot revert & busy returns `409` | `test_phase2_remediation.py::test_cancelled_workflow_cannot_revert_and_busy_returns_409` | PASSED |
| Subprocess cancellation (`Popen` terminate) | `test_phase2_remediation.py::test_run_cancellable_cli_terminates_subprocess` | PASSED |
| Global heavy-inference scheduler exclusivity | `test_phase2_remediation.py::test_global_resource_lock_prevents_overlap` | PASSED |
| Delete endpoints & disk cleanup | `test_phase2_remediation.py::test_delete_endpoints_and_disk_cleanup` | PASSED |
| Cancel running job | `test_core.py::test_cancel_running_job` | PASSED |
| Disk admission & unavailable model guard | `test_core.py::test_admission_model_unavailable_and_disk_full` | PASSED |
| `GET /projects/{id}/assignments` endpoint | Isolated API probe (`200`, `has_char: true`) | PASSED |

## Packaging & Isolation
- `dist/Local AI Creator Studio.app` rebuilt in release mode (`10.27s`, ad-hoc signed).
- All automated tests and benchmarks use isolated `tempfile.TemporaryDirectory` instances so existing user data and local databases remain completely untouched.
