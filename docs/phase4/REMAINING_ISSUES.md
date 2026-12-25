# Phase 4 — Remaining Issues

**Date:** 2026-12-25

1. **Automated Screenshots & XCUITest (`P4.5`):** Interactive Dark/Light/TR/EN screenshot capture and VoiceOver walkthrough remain manual pending a GUI test session.
2. **Project Edit UI & Character Edit UI:** Backend `PUT /projects/{id}` and `PUT /characters/{id}` exist and are typed in `APIClient`, while inline edit forms in the `Projects` and `Characters` views are still minimal.
3. **Workflow Definition Create UI:** `POST /workflow-definitions` exists in backend; UI currently exposes list/inspect/delete (create JSON editor deferred to Phase 5 alongside graph editor).
4. **Deferred Optional Models:** `ChatR Omni 4-bit`, `PhotoAgent UGC 7B GGUF`, `SeedVR2 3B`, `Z-Image Turbo Q6`.
5. **M6 Commercial Distribution:** Developer ID signing/notarization, embedded Python runtime bundling, and clean-Mac offline install remain deferred.
6. **Test Warning:** `StarletteDeprecationWarning` for `httpx` in `TestClient` (`httpx2` migration pending).
