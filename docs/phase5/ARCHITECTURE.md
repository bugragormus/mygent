# Phase 5 — Visual Workflow Studio Architecture (P5.0)

**Date:** 2026-12-25  
**Base Commit:** `67b387c` (`main` @ `origin/main`)

## 1. Existing Workflow Audit
- **`WorkflowDefinition` (SQLite v5):** Linear/state-machine step list (`id`, `agent_id`, `capability`, `on_success`, `on_retry`, `on_failure`, `max_retries`). Seeded with `campaign-standard-v1`.
- **`WorkflowEngine` (`backend/src/studio/workflows/engine.py`):** Executes the fixed `plan → generate → review → revise (max 2) → awaiting_human_review` pipeline using the global `Scheduler.acquire_heavy_slot()` lock and cancellable `Popen` subprocesses.
- **Gap for Phase 5:** Needs a **typed node-and-edge DAG schema** (`GraphWorkflow`), canvas layout metadata (`position: {x, y}`), typed port compatibility validation, cycle detection (DAG + explicit bounded retry nodes only), real graph-to-runtime execution with conditional branching, per-node live execution state (`idle`/`queued`/`running`/`succeeded`/`failed`/`cancelled`/`skipped`/`awaiting_human_approval`), draft vs published immutable versions, and a **native SwiftUI/AppKit canvas** (no embedded web editor).

## 2. Backward Compatibility Strategy
- Existing `workflow_definitions` (v5) and `workflow_runs` tables remain **100% intact** and untouched.
- SQLite **migration v6** adds:
  - `graph_workflows`: versioned DAG definitions (`id`, `project_id`, `name`, `description`, `version`, `status` [`draft`/`published`], `graph_json`, `schema_version`, `created_at`, `updated_at`).
  - `graph_runs`: execution instances (`id`, `graph_id`, `graph_version`, `status`, `node_states_json`, `outputs_json`, `error_message`, `started_at`, `finished_at`, `created_at`).
- All heavy inference inside graph execution (`image_generation`, `image_editing`, `creative_planner`, `visual_quality_review`, `prompt_revision`) **must** go through the existing global `Scheduler.acquire_heavy_slot()` lock and preserve `cancel_event`, provenance (`parent_ids`, `synthetic_label`), and commercial export enforcement.

## 3. Execution Semantics
1. **Validate before run:** Check typed port compatibility, required inputs, DAG acyclicity (Kahn's topological sort), model availability, agent permission allowlist, and license status.
2. **No arbitrary cycles:** Loops are disallowed in graph edges; bounded retries exist strictly inside the explicit `bounded_retry` / retry parameter contract (`max_retries <= 3`).
3. **Conditional branching:** `conditional` nodes evaluate deterministic predicates on upstream JSON fields (e.g., `review.verdict == "pass"`), activating `true` or `false` branch and marking the unselected branch **`skipped`**.
4. **Live SSE events:** Every node transition emits `graph_node_updated` (`run_id`, `node_id`, `status`, `elapsed_ms`, `summary`, `asset_id`, `error`) so the native SwiftUI canvas updates live without polling storms.
5. **Cancellation & recovery:** Checking `cancel_event` before and after every node guarantees cancelled runs never revert; startup marks any `running` `graph_runs` as `interrupted`.
