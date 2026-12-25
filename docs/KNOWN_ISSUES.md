# Known Issues — MyGent (Reconciled at Phase 5.1)

Last reconciled: **2026-12-25** (against commit `f0fb064`)

## Resolved in Phase 2–5.1 (Removed from Open List)
- ~~Global scheduler overlap~~ — Fixed via `Scheduler.acquire_heavy_slot()` (`200aaff`).
- ~~Model-to-CLI routing bug~~ — Fixed via `ARCHITECTURE_ROUTES` (`200aaff`).
- ~~LLM-based prompt revision (`M3.3`)~~ — Implemented in `MlxLmPlanner.revise_prompt()` (`398784c`).
- ~~Character reference images in VLM review (`M3.4`)~~ — Wired via `reference_image_paths` (`8260dfb`).
- ~~Project, AgentConfig & WorkflowDefinition backend CRUD (`M3.2`, `M3.5`)~~ — Implemented (`e046ef1`, `633e8a0`).
- ~~KeychainStore, BackendManager, targeted SSE patching (`M3.6`)~~ — Implemented (`ce36b00`).
- ~~`GET /projects/{id}/assignments` endpoint~~ — Verified implemented (`200 OK`).
- ~~`tpl-quality-retry` output payload mismatch (`Output asset {'id': '`)~~ — Fixed in `f0fb064` (`Output asset b402194a`).
- ~~Missing native JSON import (`NSOpenPanel`) & Paste controls in `VisualWorkflowStudioView`~~ — Added in `f0fb064`.

## Open Issues (Active)
1. **Interactive GUI / Screen Recording Verification (`BLOCKED`):** `screencapture -x` fails with `could not create image from display` in the non-interactive shell environment; manual Dark/Light/TR/EN 11-workspace inspection and VoiceOver walkthrough remain pending.
2. **60-Minute Sustained Stability Benchmark (`DEFERRED`):** Stopped cleanly after `3/3` passing cycles at user request (`docs/verification/evidence/phase51_soak_60m.json`).
3. **Unverified / Deferred Large Models:**
   - `VisualInference/ChatR-Omni-Image-2.1-Uncensored-MLX-4bit` (`9.91 GB`, `license:other`, SHA `2f02ad87...`): `experimental`, `research-only`, commercial export blocked.
   - `prithivMLmods/PhotoAgent-UGC-Reward-7B-GGUF` (`5.16 GB` Q4+mmproj, `license:mit`, SHA `d62a7a64...`): requires `llama.cpp` (not installed).
   - `SeedVR2 3B`: `mflux-upscale-seedvr2` CLI installed, repo pinning deferred.
   - `Z-Image Turbo Q6` (`7.87 GB`, Apache-2.0): deferred.
4. **Download Progress Granularity:** Stage-based progress (`0.05 → 0.7 → 0.9 → 1.0`); per-byte HF callback deferred.
5. **Test Warning:** `StarletteDeprecationWarning` for `httpx` in `TestClient` (`httpx2` migration pending).
6. **Distribution (`M6`):** `dist/Local AI Creator Studio.app` is ad-hoc signed and depends on external `uv`/MLX tools. Not commercially release-ready.


## Phase 6.6A Notes (2026-12-25)
- **Phase 6.5B Video:** Intentionally deferred by owner (research preserved under `docs/phase6/VIDEO_*.md`).
- **Phase 6.6B Audio:** Pending owner approval to create isolated `audio-env/` and download `Kokoro-82M` (`0.305 GiB`) + `Chatterbox Multilingual v3` (`~2.98 GiB`).


## Phase 6.7A & Phase 6.9 Backlog (2026-12-25)
- **Release-blocking:** Combined image+audio human approval scope; commercial packaging/signing/notarization/clean-Mac install.
- **Phase 6.9 verification backlog:** See `docs/phase6/CHARACTER_REMAINING_ISSUES.md`.
- **Phase 6.7B:** Pending approval for Priorities A–C (multi-ref FLUX.2, LoRA registry, Dataset Studio) and Priority D (`mflux-train` smoke test).
