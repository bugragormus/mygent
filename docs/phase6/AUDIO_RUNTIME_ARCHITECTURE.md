# Phase 6.6A — Isolated Audio Runtime Architecture (`M3`)

1. **Dedicated isolated venv:** `audio-env/` managed via `uv` with pinned `mlx-audio` and required audio deps (`soundfile`, `numpy`) — **zero changes** to `backend/.venv`, `~/.local/share/uv/tools/mflux/`, or `llama.cpp`.
2. **SDK integration:** New `AudioAdapter` registered in `backend/src/studio/adapters/sdk.py` exposing `tts`, `multilingual-tts`, `turkish-tts`, and `voice-cloning` capabilities via `GET /hub/runtimes`.
3. **Global Scheduler Exclusivity:** Runs strictly under `Scheduler.acquire_heavy_slot(cancel_event, owner="audio:...")`.
4. **Deterministic FFmpeg Post-Processing (`M6`):** Uses already-installed **`ffmpeg 9.1`** for WAV/MP3 conversion, silence trimming, concatenation, fades, loudness normalization (`loudnorm`), and sample-rate conversion — clearly separated from AI generation.
5. **Security & Offline Rules:** No cloud fallback, no silent unpinned downloads, SHA-256 verification before activation, SIGTERM→SIGKILL cancellation, partial file cleanup, and full SQLite provenance.
