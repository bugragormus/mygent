# Phase 6.6B — Audio Quality Evaluation Checklist (`OWNER REVIEW REQUIRED`)

Because the agent cannot listen to audio waveforms, **all subjective listening criteria remain `OWNER REVIEW REQUIRED`**. Technical header/duration/RTF validation passed for all samples below.

## Owner Listening Samples (`outputs/audio-verification/`)
1. `en_kokoro_heart_norm.wav` — Kokoro EN `af_heart` ad (`6.95s`, `RTF=0.270`)
2. `en_kokoro_adam_norm.wav` — Kokoro EN `am_adam` speed `1.05` (`6.17s`, `RTF=0.242`)
3. `tr_chatterbox_ad_norm.wav` — Chatterbox TR diacritics + date + `₺1.250` (`11.60s`, `RTF=0.505`)
4. `tr_chatterbox_ad.mp3` — FFmpeg MP3 export of TR ad (`11.60s`, `172 KB`)
5. `tr_en_mixed_chatterbox_norm.wav` — Chatterbox mixed TR-EN (`4.44s`, `RTF=0.529`)
6. `en_chatterbox_norm.wav` — Chatterbox EN (`4.32s`, `RTF=0.473`)
7. `en_chatterbox_synth_ref_norm.wav` — Chatterbox synthetic-reference conditioning (`5.90s`, `RTF=0.743`)
8. `dialogue_2speaker_en.wav` — 2-speaker EN dialogue assembled via FFmpeg (`13.47s`)

Check: pronunciation, Turkish diacritics (`ç, ğ, ı, ö, ş, ü`), number/currency reading, prosody, artifacts, and segment transition pause.
