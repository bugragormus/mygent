# Phase 6.6A — Audio Verification Plan (`M8`)

Short real-inference acceptance matrix to execute in Phase 6.6B (extended soak requires separate approval):
1. Short English commercial script (`Kokoro-82M` + `Chatterbox`).
2. Short Turkish commercial script (`Chatterbox Multilingual`).
3. Turkish names & diacritics (`ç, ğ, ı, İ, ö, ş, ü`).
4. Numbers, dates, and prices (`₺1.250`, `25 Aralık 2026`).
5. Mixed Turkish-English brand/product text.
6. Long-form multi-segment narration + FFmpeg concatenation & fade.
7. Multiple voice presets (Kokoro).
8. Authorized short reference voice cloning (Chatterbox, synthetic/owner-owned clip only).
9. Repeatability, mid-flight cancellation, offline mode, malformed/empty input rejection.
10. WAV & MP3 export + SHA-256 + `parent_ids` provenance.
11. Existing image/LLM/VLM/PhotoAgent/SeedVR2 regression suite.

Recorded metrics per test: generation latency, audio duration, **Real-Time Factor (RTF)**, peak memory (where measurable), swap delta, thermal state, file size, sample rate, and clearly labeled subjective pronunciation notes.
