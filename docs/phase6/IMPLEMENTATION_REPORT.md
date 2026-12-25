# Phase 6 — Implementation Report (`P6.0–P6.1`)

**Date:** 2026-12-25  
**Scope Completed:** `P6.0` (Close Phase 5 Gaps) & `P6.1` (Advanced Runtime Infrastructure)  
**Scope Awaiting Approval:** `P6.2–P6.7` (Large model downloads & training)

## P6.0 — Closed Phase 5 Gaps
- Added toggleable **Marquee Selection** (`marqueeMode` + dashed selection rectangle + intersection selection) in `desktop/Sources/CreatorStudioApp/Features/VisualWorkflowStudioView.swift`.
- Verified failing quality-review branch → prompt revision → bounded output via `backend/tests/test_phase6_p60.py::test_failing_quality_branch_triggers_prompt_revision_and_bounded_output`.
- Verified human approval pause & real `/assets/{id}/approve` endpoint via `test_human_approval_node_pauses_and_approves_asset`.
- Verified published workflow persistence and reopening across fresh app/DB instances via `test_workflow_version_persistence_and_reopening`.

## P6.1 — Advanced Runtime Infrastructure
- Extended `backend/src/studio/adapters/sdk.py` with `RuntimeProbe`, `_find_binary()`, `_probe_version()`, and `discover_local_runtimes()`.
- Live detection confirmed **`llama-cli` & `llama-mtmd-cli` `version 1.1.1 (build 12977)`**, **`mflux-upscale-seedvr2`**, **`mflux-lora-library`**, **`mflux-train`**, **`ffmpeg 9.1`**, and **`espeak-ng 1.52.0`** are already installed locally.
- Exposed bearer-protected `GET /hub/runtimes` in `backend/src/studio/api/app.py` returning live runtime probes, `free_disk_gb`, and `memory_free_pct`.
- Updated `llama-cpp-reward` and registered `mflux-seedvr2-upscale` dynamically based on live binary availability.
- Added `backend/tests/test_phase6_p61.py` (3 passing tests).
