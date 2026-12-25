# Phase 5.1 — Acceptance Matrix

**Last updated:** 2026-12-25  
**Latest Commit:** `f0fb064` (+ verification reports)  
**Overall Gate:** **CONDITIONAL** (interactive GUI TCC blocked; 60m soak stopped early at user request)

| Stage | Criterion | Status | Implementation / Test Evidence |
|---|---|---|---|
| **V0** | Baseline audit & regression snapshot | **VERIFIED** | `docs/verification/BASELINE_AUDIT.md` (`77bae75`) |
| **V1** | `tpl-quality-retry` typed asset UUID contract | **VERIFIED** | `f0fb064`, `test_phase51_verification.py`, real run `a07f88ce` → `Output asset b402194a` |
| **V1** | All 5 graph templates + JSON round-trip | **VERIFIED** | `test_phase51_verification.py::test_all_five_templates_execute_and_roundtrip_json` |
| **V1** | Native JSON import (`NSOpenPanel`) & Paste | **VERIFIED (build)** | `VisualWorkflowStudioView.swift` (`f0fb064`), release bundle packaged |
| **V1** | Real hardware 3-template execution | **VERIFIED** | `scripts/phase5_real_graphs.py` (`36.90s` / `34.38s` / `29.33s`) |
| **V1** | Cycle rejection & publish/run gate | **VERIFIED** | `test_validator_rejects_cycles_and_bad_port_types` + API probe (`400`) |
| **V2** | Agent config, disabled check & memory isolation | **VERIFIED** | `test_agent_studio.py`, `test_phase51_verification.py` |
| **V2** | LLM-based prompt revision & report separation | **VERIFIED** | `test_quality_engine.py`, real Qwen3/Qwen2.5-VL graph runs |
| **V3** | Character CRUD, PUT, versioning & ref forwarding | **VERIFIED** | `test_character_engine.py`, API probe (`200`), `GET /projects/{id}/assignments` |
| **V4** | Auth (`401`), loopback, path traversal, commercial `403` | **VERIFIED** | `docs/verification/MODEL_SECURITY_VERIFICATION.md` |
| **V4** | SHA-256 corruption detection & pinned models | **VERIFIED** | `test_phase51_verification.py::test_snapshot_integrity_detects_single_byte_corruption` |
| **V5** | Interactive 11-workspace GUI screenshots & VoiceOver | **BLOCKED** | `screencapture -x` denied (`could not create image from display`) |
| **V6** | Restart recovery, cancellation, global scheduler lock | **VERIFIED** | `docs/verification/LIFECYCLE_VERIFICATION.md` |
| **V7** | 60-minute sustained mixed-model stability benchmark | **DEFERRED** | Stopped at user request after `3/3` passing cycles (`docs/verification/evidence/phase51_soak_60m.json`) |
| **V8** | Full backend + Swift regression suite & release build | **VERIFIED** | `43 passed, 1 skipped` pytest · `5 passed` Swift · `dist/Local AI Creator Studio.app` |
| **V9** | Verification reports & living docs updated | **VERIFIED** | `docs/verification/*.md`, `docs/HANDOFF.md`, `docs/STATUS.md`, `docs/KNOWN_ISSUES.md` |


## Update — Phase 6.2 & 6.3 (2026-12-25)
- **Visual Acceptance (V5):** Updated to **`USER-VERIFIED`** (project owner manually tested and approved the running macOS app). Automated `screencapture` / VoiceOver remains unverified due to macOS TCC.
- **Human Approval Continuation (`M0`):** Updated to **`VERIFIED`** (`POST /graph-runs/{id}/approve`, `409` duplicate guard, reject → `cancelled`, real `tpl-ugc-production-enhanced` run `d2a4c282` resumed to `succeeded`).
- **PhotoAgent (`M2`) & SeedVR2 3B (`M3`):** **`VERIFIED`** via real local inference and SHA-256 confirmed artifacts.
