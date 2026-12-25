# Phase 5.1 — Visual Workflow Verification (V1)

**Commit:** `f0fb064`  
**Status:** **VERIFIED** (backend contracts, real 3-template execution, JSON round-trip, cycle rejection, restart recovery)

## Root Cause Fix: `tpl-quality-retry` Output Payload Contract
- **Symptom:** Prior real run of `tpl-quality-retry` produced `n6.summary = "Output asset {'id': '"` because `conditional` node `n4` emitted the `review` dict on its `true` port instead of a typed `asset_id`.
- **Fix (`f0fb064`):**
  - `backend/src/studio/workflows/graph_schema.py`: Added optional `image: PortType.IMAGE` input to `conditional` and edge `e5b: n2.image -> n4.image` in `tpl-quality-retry`.
  - `backend/src/studio/workflows/graph_executor.py`: Updated `conditional` to emit `inputs["image"]` on `true` and `inputs["review"]` on `false`; updated `asset_output` to validate the `asset_id` exists in SQLite and raise explicitly on invalid payloads.
  - `backend/src/studio/storage/graphs_store.py`: Updated `seed_templates()` to `INSERT OR REPLACE` strictly for `is_template = 1` rows so existing databases adopt the corrected template schema.
  - `desktop/Sources/CreatorStudioApp/Features/VisualWorkflowStudioView.swift`: Added native `importJSON()` (`NSOpenPanel`), `pasteNodes()`, and Inspector buttons for `Import JSON` and `Paste`.

## Real Hardware Execution Evidence (`scripts/phase5_real_graphs.py`)
Executed on Apple M4 Pro 24 GB with real MLX/mflux models:

| Template | Run ID | Status | Elapsed | Key Output |
|---|---|---|---|---|
| `tpl-image-edit` | `99246740-ca1f-4340-94da-422228ed60dc` | `succeeded` | `36.90 s` | `n2`: `14aa4be5` (`21.4s`) → `n4` FLUX.2: `6b865c53` (`15.1s`) → `n5`: **`Output asset 6b865c53`** |
| `tpl-multi-agent-campaign` | `474ff682-1fbe-4725-9c73-14bbaca4aa2e` | `awaiting_human_approval` | `34.38 s` | `n2` Qwen3 (`3.5s`) → `n3` Z-Image: `e8a768fd` (`21.4s`) → `n4` Qwen2.5-VL: `pass` (`9.1s`) → `n5`: `Awaiting human approval for e8a768fd` |
| `tpl-quality-retry` | `a07f88ce-90cf-4d97-804b-6118f7ef01bb` | `succeeded` | `29.33 s` | `n2`: `b402194a` (`21.0s`) → `n3`: `pass` (`8.0s`) → `n4`: `Branch -> true` → `n5`: **`skipped`** → `n6`: **`Output asset b402194a`** |

## Automated Fixture & Contract Tests
- `tests/test_phase51_verification.py::test_tpl_quality_retry_outputs_typed_asset_id` — **PASSED**
- `tests/test_phase51_verification.py::test_all_five_templates_execute_and_roundtrip_json` — **PASSED**
- `tests/test_visual_workflows.py::test_catalog_has_14_supported_nodes_and_5_valid_templates` — **PASSED**
- `tests/test_visual_workflows.py::test_validator_rejects_cycles_and_bad_port_types` — **PASSED**
- `tests/test_visual_workflows.py::test_publish_immutability_and_duplicate_version` — **PASSED**
- `tests/test_visual_workflows.py::test_execute_conditional_branches_both_paths` — **PASSED**
- `tests/test_visual_workflows.py::test_graph_restart_recovery_and_human_approval` — **PASSED**
- `tests/test_workflows.py::test_workflow_retry_cap_is_bounded_to_two` — **PASSED**
- `tests/test_workflows.py::test_workflow_reviewer_error_never_auto_approves` — **PASSED**
- Cycle-graph draft vs gate check: `POST /graphs` saves draft (`201`), `POST /graphs/{id}/validate` returns `valid: false`, `POST /graphs/{id}/publish` returns `400`, `POST /graphs/{id}/run` returns `400`.
