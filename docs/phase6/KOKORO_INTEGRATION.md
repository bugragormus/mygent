# Phase 6.6B — Kokoro-82M-bf16 Integration

- **Repository:** `mlx-community/Kokoro-82M-bf16` @ `a71e4d38b236d968966a2002c4c895dbd12b1c3c`
- **License:** `Apache-2.0` (`commercial_status: allowed`)
- **Runtime:** Isolated `audio-env/.venv` (`mlx==0.33.0`, `mlx-audio==0.6.13`, `misaki[en]`, `en_core_web_sm==3.8.0` pre-installed offline)
- **Downloaded presets:** `af_heart`, `af_bella`, `am_adam`, `am_michael`, `bf_emma`, `bm_george` (all SHA-256 verified)
- **Real hardware results:** `af_heart` `6.95s` audio in `1.88s` (`RTF=0.270`), `am_adam` `6.17s` audio in `1.50s` (`RTF=0.242`), model load `0.03s`, `24 kHz`.
- **Language note:** English only — native Turkish explicitly rejected (`400 UNSUPPORTED_LANGUAGE`).
