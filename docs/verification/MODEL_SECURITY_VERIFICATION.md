# Phase 5.1 — Model Hub & Security Verification (V4)

**Status:** **VERIFIED**

## Security & Isolation Verification (Isolated Temp DB Probe + Pytest)
| Check | Result | Evidence |
|---|---|---|
| `/health` public (`200`) | PASS | `health_public_200: true` + `test_api_auth_required_and_health_public` |
| Missing bearer token rejected (`401`) | PASS | `missing_token_401: true` |
| Invalid bearer token rejected (`401`) | PASS | `wrong_token_401: true` |
| Loopback-only guard in Swift client | PASS | `APIDecodingTests.testLoopbackURLGuardRejectsRemoteHost` |
| Path traversal blocked (`400/403/404`) | PASS | `path_traversal_blocked: true` + `test_path_traversal_blocked` |
| Commercial export gate (`403` non-allowed, `200` allowed) | PASS | `test_core.py::test_generate_approve_and_commercial_gate` |
| Registry contains all active models | PASS | `test_phase2_remediation.py::test_registry_contains_all_active_models` |
| Explicit architecture routing | PASS | `test_phase2_remediation.py::test_mflux_adapter_routes_every_architecture_explicitly` |
| Unsupported models & constraints rejected | PASS | `test_phase2_remediation.py::test_admission_enforces_constraints_and_unsupported_models` |
| Adapter SDK capability discovery | PASS | `test_model_hub.py::test_adapter_sdk_capability_discovery` |
| Arbitrary HF repo never assumed executable | PASS | `test_model_hub.py::test_hf_entry_never_assumes_arbitrary_repo_is_executable` |
| Download cancel & checksum verification fixture | PASS | `test_model_hub.py::test_download_cancel_and_verify_fixture` |
| Single-byte corruption detected by SHA-256 | PASS | `test_phase51_verification.py::test_snapshot_integrity_detects_single_byte_corruption` |

## Active Commercial Status Snapshot
- `z-image-turbo-q4` (`Apache-2.0`): `allowed`
- `flux2-klein-4b-q4` (`Apache-2.0`): `allowed`
- `qwen3-4b-4bit` (`Apache-2.0`): `allowed`
- `qwen25-vl-7b-4bit` (`Apache-2.0`): `allowed`

No session tokens, API keys, or model weights are stored in Git or logged in verification reports.
