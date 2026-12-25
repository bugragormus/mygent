# Phase 6.6C — Offline & Security Verification (`M4`, `M11`)

## Offline Verification (`docs/phase6/evidence/phase66c_offline_verification.json`)
- Executed with `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1`.
- **Kokoro-82M-bf16:** `kokoro_offline_ok: true` (`40.65s` @ `24,000 Hz`).
- **Chatterbox Multilingual V3:** `chatterbox_offline_ok: true` (`36.10s` @ `24,000 Hz`).
- **FFmpeg 9.1 `loudnorm`:** `ffmpeg_24k_preserved: true` (explicit `-ar 24000`, fixing the 192 kHz bloat bug).

## Security & Rights Verification (`backend/tests/test_phase66c_closure.py`)
- Custom reference voices without explicit `commercial_allowed` default strictly to **`False`** (`restricted`).
- Commercial export (`POST /audio/assets/{id}/export?fmt=mp3&mode=commercial`) returns **`403 COMMERCIAL_EXPORT_BLOCKED`** even during format conversion.
- Deleting a voice profile referenced by historical audio assets returns **`409 PROFILE_IN_USE`**.
- `reference_audio_path` is strictly resolved via `safe_resolve(settings.assets_dir, ...)`.
