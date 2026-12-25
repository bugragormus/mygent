# Handoff — MyGent (Local AI Creator Studio)

**Updated:** 2026-12-25  
**Phase Status:** **Phase 8.1 Technical Blockers RESOLVED** — standalone managed runtimes + LGPL static FFmpeg 7.1.1 verified with Homebrew excluded from `PATH`.  
**Branch / Remote:** `main` → `https://github.com/bugragormus/mygent.git`

## Verified State
- **Managed runtime root:** `~/Library/Application Support/MyGent/` (`5.5G` total; `48 GiB / 460 GiB` free disk, `+18 GiB` above `30 GiB` reserve).
  - `uv 0.14.0` (SHA-256 verified), Python `3.12.16`, `backend/.venv` (`22` pkgs), `mflux==0.25.0`, `mlx-lm==0.32.2`, `mlx-vlm==0.8.6`, `audio-env/.venv` (`98` pkgs), `llama.cpp b13710` (MIT, `44M`), static LGPL `ffmpeg 7.1.1` + `ffprobe 7.1.1` (`20M` each, `--disable-gpl --disable-nonfree --disable-version3 --enable-videotoolbox --enable-audiotoolbox`).
- **Zero-Homebrew workflow verified (`PATH="$MYGENT_HOME/bin:/usr/bin:/bin:/usr/sbin:/sbin"`, `HF_HUB_OFFLINE=1`):**
  - `10/10` runtime probes resolved under `MYGENT_HOME/bin/`.
  - Real `z-image-turbo-q4` (`512×512`): `52951a11-e5e8-40fe-b0f6-f6f3127ffb09` → `succeeded df49acec-4cd9-483b-be64-966a60c12653` (`227,637 B`).
  - Real `kokoro-82m-bf16`: `voiceover.wav` (`24000 Hz`, `3.55s`, `170,444 B`, `15.28s`).
  - Real LGPL FFmpeg 7.1.1 `h264_videotoolbox` + `mov_text`: `no_homebrew_campaign.mp4` (`720×1280`, `3.0s`, `h264`/`aac` `48000 Hz`, `644,644 B`, `1.16s`).
- **Regression tests:** Backend `79 passed, 1 skipped, 1 warning` (`21.28s`), Swift `5/5 passed` (`0.010s`).
- **Remaining external blockers:** clean-Mac VM test, `CODESIGN_IDENTITY` + `NOTARY_PROFILE` for public signing/notarization, owner visual/VoiceOver review.
