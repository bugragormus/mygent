# Known Issues — MyGent (Local AI Creator Studio)

Last updated: 2026-12-25 (after **M3.1 — Model Hub 2.0**)

## Open Issues (Scheduled for M3.2–M3.7)
1. **Embedded Backend Lifecycle & Keychain (`M3.6`):** SwiftUI app still expects `scripts/dev.sh` to start the loopback backend and holds the session token in memory only.
2. **Targeted SSE Patching (`M3.6`):** SwiftUI SSE listener triggers `refreshAll()` per event rather than patching individual records incrementally.
3. **LLM-Based Prompt Revision (`M3.3`):** `MlxLmPlanner.revise_prompt()` currently delegates to `RuleBasedPlanner`.
4. **Character Reference Images in VLM Review (`M3.4`):** `MlxVlmReviewer` receives character text context but does not yet pass reference PNGs for visual identity comparison.
5. **Project, AgentConfig & Versioned Workflow CRUD (`M3.2`, `M3.5`):** SQLite tables `projects` and `agent_configs` exist in schema v1 without full CRUD endpoints or UI screens.
6. **File Modularization & TR/EN Localization (`M3.6`):** `ContentView.swift` and `api/app.py` remain single large files; `Localizable.xcstrings` and accessibility labels are pending.
7. **Unverified / Uninstalled Model Integrations (`M3.1`):**
   - `VisualInference/ChatR-Omni-Image-2.1-Uncensored-MLX-4bit` (`9.91 GB`, `license:other`, SHA `2f02ad87...`): `experimental`, `research-only`, commercial export blocked. Not downloaded.
   - `prithivMLmods/PhotoAgent-UGC-Reward-7B-GGUF` (`Q4_K_M` `4.36 GB` + `mmproj-q8_0` `0.80 GB` = `5.16 GB`, `license:mit`, SHA `d62a7a64...`): requires `llama.cpp` (`llama-mtmd-cli`, not installed). Not downloaded.
   - `SeedVR2 3B`: `mflux-upscale-seedvr2` CLI is installed, no verified HF repo pinned/downloaded yet.
8. **Download Progress Granularity:** Stage-based progress (`0.05 → 0.7 → 0.9 → 1.0`); per-byte HF callback deferred.
9. **Test Warning:** `StarletteDeprecationWarning` for `httpx` in `TestClient` (`httpx2` migration pending).
10. **Distribution (`M6`):** `dist/Local AI Creator Studio.app` is ad-hoc signed and depends on external `uv`/MLX tools. Not commercially release-ready.
