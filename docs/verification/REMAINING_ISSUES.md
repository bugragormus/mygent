# Phase 5.1 — Remaining Issues

**Last updated:** 2026-12-25  
**Resolved in Phase 5.1 (removed from open list):**
- ~~`tpl-quality-retry` output payload mismatch (`Output asset {'id': '`)~~ — Fixed in `f0fb064` and verified on real hardware (`Output asset b402194a`).
- ~~Missing native JSON import (`NSOpenPanel`) & Paste controls in `VisualWorkflowStudioView`~~ — Added in `f0fb064`.
- ~~`GET /projects/{id}/assignments` listed as missing~~ — Confirmed implemented (`200 OK`).

## Active Remaining Issues
1. **Interactive GUI / Screen Recording Verification (`BLOCKED` — V5):** `screencapture -x` fails with `could not create image from display` in the non-interactive shell environment. Full 11-workspace Dark/Light/TR/EN screenshot sign-off and interactive VoiceOver walkthrough remain pending a manual desktop session.
2. **Deferred Optional Large Models (no approval to download):**
   - `VisualInference/ChatR-Omni-Image-2.1-Uncensored-MLX-4bit` (`9.91 GB`, `license:other`, `experimental`, `research-only`)
   - `prithivMLmods/PhotoAgent-UGC-Reward-7B-GGUF` (`5.16 GB` Q4+mmproj, `license:mit`, needs `llama.cpp`)
   - `SeedVR2 3B` (repo pinning deferred)
   - `Z-Image Turbo Q6` (`7.87 GB`, `Apache-2.0`)
3. **Download Progress Granularity:** Stage-based progress (`0.05 → 0.7 → 0.9 → 1.0`); per-byte HF callback deferred.
4. **Test Warning:** `StarletteDeprecationWarning` for `httpx` in `TestClient` (`httpx2` migration pending).
5. **Commercial Distribution Packaging (Deferred beyond Phase 5.1):** `dist/Local AI Creator Studio.app` is ad-hoc signed and depends on external `uv`/MLX tools. Not commercially release-ready.
