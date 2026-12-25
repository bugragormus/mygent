# Architecture & Code Quality Review

## 1. Repository Structure & Modularity
```text
backend/src/studio/
  adapters/   base.py, mflux.py, mlx_agents.py, mock.py
  agents/     roles.py
  api/        app.py (439 LOC), main.py
  domain/     models.py
  scheduler/  runner.py
  storage/    assets.py, db.py, repository.py (659 LOC)
  workers/    [EMPTY]
  workflows/  engine.py
desktop/Sources/CreatorStudioApp/
  APIClient.swift, ContentView.swift (547 LOC), CreatorStudioApp.swift, Models.swift, StudioViewModel.swift (339 LOC)
```
- **Strengths:** Clean separation between domain schemas, SQLite repository, adapter protocol, scheduler, workflow engine, FastAPI layer, and SwiftUI client. Subprocess isolation cleanly reclaims Metal memory on exit.
- **Structural Debt:**
  - `backend/src/studio/workers/` and `fixtures/` are empty directories.
  - `backend/src/studio/api/app.py` (439 LOC) mixes route handlers, auth, CORS, memory probing, lifecycle management, and workflow threading in one function (`create_app`).
  - `desktop/Sources/CreatorStudioApp/ContentView.swift` (547 LOC) puts all 7 screens into one file.

## 2. Specific Technical Findings

| ID | Severity | File & Line | Finding |
|---|---|---|---|
| ARCH-01 | **Critical** | `backend/src/studio/adapters/mflux.py:67-80` | Text-to-image requests for non-Z-Image models (`flux2-klein-4b-q4`, `chatr-omni-2.1-mlx-4bit`) are routed to `mflux-generate-z-image-turbo --base-model z-image-turbo`. |
| ARCH-02 | **High** | `backend/src/studio/workflows/engine.py:98,156` | `MlxLmPlanner.plan()` and `MlxVlmReviewer.evaluate()` execute **outside** `Scheduler`'s single-worker lock. Concurrent Image Studio jobs can run alongside LLM/VLM inference on 24 GB RAM. |
| ARCH-03 | **High** | `backend/src/studio/storage/repository.py:303-317` | `recover_interrupted_jobs()` only recovers `jobs`. Any `workflow_runs` left in `running` stay stuck in `running` forever after restart. |
| ARCH-04 | **High** | `backend/src/studio/api/app.py:329-336` + `engine.py:191` | `cancel_workflow()` updates DB to `cancelled` immediately, but `_worker()` can race and overwrite status with `awaiting_human_review` if `cancel_event` triggers at loop exit. |
| ARCH-05 | **Medium** | `desktop/Sources/CreatorStudioApp/StudioViewModel.swift:283-299` | SSE listener calls `refreshAll()` (6 parallel HTTP requests) on **every** event, causing unnecessary request storms during multi-shot workflows. |
| ARCH-06 | **Medium** | `backend/src/studio/adapters/mlx_agents.py:135,169` | `MlxLmPlanner.revise_prompt()` delegates to `RuleBasedPlanner`. `MlxVlmReviewer.evaluate()` accepts `character: Character | None` but ignores it completely (no reference-image consistency check). |
| ARCH-07 | **Medium** | `backend/src/studio/adapters/mlx_agents.py:97,194` | `mlx_lm.generate` and `mlx_vlm.generate` use blocking `subprocess.run()` rather than cancellable `Popen` loops, so stopping a workflow mid-plan or mid-review waits until subprocess completion or timeout. |
| ARCH-08 | **Medium** | `backend/src/studio/storage/db.py` | `projects` and `agent_configs` tables exist in schema v1 but have zero repository methods, API endpoints, or UI screens. |
| ARCH-09 | **Low** | `backend/src/studio/api/app.py:329` | Dead fallback `active_workflow_cancel.get("__pending__")` left over from pre-async workflow code. |
| ARCH-10 | **Low** | `backend/src/studio/workflows/engine.py:154` | `assert asset is not None` used in production path instead of explicit error handling. |
| ARCH-11 | **Low** | `backend/src/studio/adapters/mflux.py:48` | `load()` requires `"text-to-image"` even if an edit-only model were registered later. |
| ARCH-12 | **Low** | `desktop/Sources/CreatorStudioApp/APIClient.swift:139` | `streamEvents()` passes empty `Data()` to `validate()`, discarding HTTP error details on non-200 SSE responses. |
| ARCH-13 | **Low** | `backend/src/studio/adapters/mlx_agents.py:123` | `steps=9` is hardcoded for all planner-generated shots regardless of model. |

## 3. Hardcoded Values, Mocks & Dead Code
- `backend/src/studio/adapters/mlx_agents.py:14-15`: `DEFAULT_PLANNER_MODEL` and `DEFAULT_REVIEWER_MODEL` hardcoded outside DB `models` table.
- `desktop/Sources/CreatorStudioApp/StudioViewModel.swift:115`: `"flux2-klein-4b-q4"` and `steps: 4` hardcoded in `editAsset()`.
- `backend/src/studio/adapters/mock.py`: Strictly dev/test mock (not silently wired into production).
- No fabricated metrics or fake success states found in UI or backend.
