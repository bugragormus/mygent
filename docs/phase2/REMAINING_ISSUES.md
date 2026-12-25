# Phase 2 Remaining Issues (Out of Scope for P0/P1)

**Date:** 2026-12-25

These P2/P3 items from the original audit remain open intentionally until the next product phase is approved:

## P2 — UX & Core Product Gaps
1. **Embedded Backend Lifecycle & Keychain Token (`SEC-04`):** SwiftUI app still expects the backend to be started separately (`scripts/dev.sh`) and holds the session token in memory only.
2. **Targeted SSE Patching (`ARCH-05`):** SSE client still triggers `refreshAll()` per event instead of patching individual records incrementally.
3. **Character Reference Images in VLM Review (`ARCH-06`):** `MlxVlmReviewer` now receives character appearance/style text context, but does not yet pass reference PNGs for visual consistency scoring.
4. **LLM-based Prompt Revision (`ARCH-06`):** `MlxLmPlanner.revise_prompt()` still delegates to `RuleBasedPlanner`.
5. **Project & AgentConfig CRUD (`ARCH-08`):** Schema v1 tables exist, no API endpoints or UI screens yet.
6. **File Modularization & Localization:** `ContentView.swift` and `api/app.py` remain single large files; TR/EN `Localizable.xcstrings` and accessibility labels are not yet added.
7. **Live `POST /models/download` Progress Granularity:** Currently reports stage-based progress (`0.05 → 0.7 → 0.9 → 1.0`); per-byte Hugging Face progress callback can be added later.

## P3 — Distribution & v2
8. **M6 Signing/Notarization & Runtime Bundling:** `dist/Local AI Creator Studio.app` is ad-hoc signed and depends on external `uv`/MLX tools.
9. **Optional Models:** `Z-Image Turbo Q6` (7.87 GB), `ChatR Omni 4-bit` (research-only, unverified license & routing), `SeedVR2 3B` upscale, `PhotoAgent UGC 7B GGUF`.
10. **Deprecations:** `StarletteDeprecationWarning` for `httpx` in `TestClient` (`httpx2` migration).
