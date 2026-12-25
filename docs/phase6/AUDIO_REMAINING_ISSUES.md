# Phase 6.6C — Remaining Issues (Updated & Reconciled)

## Resolved in Phase 6.6C
- ~~FFmpeg `loudnorm` outputting 192 kHz bloated WAVs~~ — Fixed in `processor.py` with explicit `-ar <target_sr>` (`24,000 Hz` / `48,000 Hz`).
- ~~Direct `DELETE` on referenced voice profiles~~ — Replaced with dependency-safe `409 PROFILE_IN_USE`.
- ~~Missing default restrictive commercial flag on reference voices~~ — Fixed (`commercial_allowed=False` when omitted).
- ~~Missing real 30s+ EN/TR long-form, TR 2-speaker dialogue, offline check, and 8-model benchmark~~ — Completed & saved under `docs/phase6/evidence/phase66c_*.json`.

## Active Remaining Items
1. **Subjective listening acceptance (`OWNER_REVIEW_REQUIRED`):** Review samples in `outputs/audio-verification/`.
2. **Audio Studio UI visual acceptance (`OWNER_REVIEW_REQUIRED`):** Inspect `AudioStudioView` in `dist/Local AI Creator Studio.app`.
3. **Audio DAG node wrappers (`M7–M9`, `PARTIAL`):** Audio REST endpoints are live; typed graph node wrappers & combined `tpl-ugc-image-voice-campaign` template are queued next.
4. **Non-blocking warning:** `StarletteDeprecationWarning` (`httpx` in `TestClient`).
5. **Commercial distribution packaging:** Ad-hoc signed local app; not commercially packaged.


## Reconciled at Phase 6.7A (2026-12-25)
- **Owner Audio Studio visual & listening acceptance:** **`USER-VERIFIED`**.
- **Phase 6.6D core integration:** Accepted for progression; remaining technical checks tracked in `docs/phase6/CHARACTER_REMAINING_ISSUES.md` (**Phase 6.9 backlog**).
