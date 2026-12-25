# Known Issues — MyGent (Reconciled at P4.0)

Last reconciled: **2026-12-25** (against commit `db448d2`)

## Resolved in Phase 2 & Phase 3 (Removed from Open List)
- ~~Global scheduler overlap~~ — Fixed via `Scheduler.acquire_heavy_slot()` (`200aaff`).
- ~~Model-to-CLI routing bug~~ — Fixed via `ARCHITECTURE_ROUTES` (`200aaff`).
- ~~LLM-based prompt revision (`M3.3`)~~ — Implemented in `MlxLmPlanner.revise_prompt()` (`398784c`).
- ~~Character reference images in VLM review (`M3.4`)~~ — Wired via `reference_image_paths` (`8260dfb`).
- ~~Project, AgentConfig & WorkflowDefinition backend CRUD (`M3.2`, `M3.5`)~~ — Implemented (`e046ef1`, `633e8a0`).
- ~~KeychainStore, BackendManager, targeted SSE patching (`M3.6`)~~ — Implemented (`ce36b00`).

## Open Issues (Active)
1. **Project Assignments Read Endpoint (`P4.4`):** `POST /projects/{id}/assignments` exists, but `GET /projects/{id}/assignments` is not yet exposed.
2. **SwiftUI Feature Coverage (`P4.1–P4.4`):** `Workflows` and `Quality Lab` screens do not exist yet; `Characters`, `Agent Studio`, `Model Hub`, `Production`, and `Settings` do not yet expose all backend CRUD/download/edit controls.
3. **Unverified / Deferred Large Models:**
   - `VisualInference/ChatR-Omni-Image-2.1-Uncensored-MLX-4bit` (`9.91 GB`, `license:other`, SHA `2f02ad87...`): `experimental`, `research-only`, commercial export blocked.
   - `prithivMLmods/PhotoAgent-UGC-Reward-7B-GGUF` (`5.16 GB` Q4+mmproj, `license:mit`, SHA `d62a7a64...`): requires `llama.cpp` (not installed).
   - `SeedVR2 3B`: `mflux-upscale-seedvr2` CLI installed, repo pinning deferred.
   - `Z-Image Turbo Q6` (`7.87 GB`, Apache-2.0): deferred.
4. **Download Progress Granularity:** Stage-based progress (`0.05 → 0.7 → 0.9 → 1.0`); per-byte HF callback deferred.
5. **Test Warning:** `StarletteDeprecationWarning` for `httpx` in `TestClient` (`httpx2` migration pending).
6. **Distribution (`M6`):** `dist/Local AI Creator Studio.app` is ad-hoc signed and depends on external `uv`/MLX tools. Not commercially release-ready.
