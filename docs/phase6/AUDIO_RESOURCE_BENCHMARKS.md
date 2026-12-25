# Phase 6.6B — Audio Resource Benchmarks & Test Report

**Date:** 2026-12-25 · **Evidence:** `docs/phase6/evidence/phase66b_audio_verification.json`

## Real Inference Benchmarks (Apple M4 Pro 24 GB)
- `en_kokoro_heart`: `6.95 s` audio in `1.88 s` (**`RTF = 0.270`**)
- `en_kokoro_adam`: `6.17 s` audio in `1.50 s` (**`RTF = 0.242`**)
- `tr_chatterbox_ad`: `11.60 s` audio in `5.86 s` (**`RTF = 0.505`**)
- `tr_en_mixed_chatterbox`: `4.44 s` audio in `2.35 s` (**`RTF = 0.529`**)
- `en_chatterbox`: `4.32 s` audio in `2.04 s` (**`RTF = 0.473`**)
- `en_chatterbox_synth_ref`: `5.90 s` audio in `4.38 s` (**`RTF = 0.743`**)
- `dialogue_2speaker_en.wav`: `13.47 s` (`646,878 B`)
- `tr_chatterbox_ad.mp3`: `11.60 s` (`172,821 B`, `mp3`)

## Automated Tests & Release Packaging
- **Backend pytest:** **`62 passed, 1 skipped, 1 warning`**
- **Swift tests:** **`5 passed, 0 failed in 0.011s`**
- **Release bundle:** `dist/Local AI Creator Studio.app` (`15.56s`, `RELEASE_SIGNED_OK`)
