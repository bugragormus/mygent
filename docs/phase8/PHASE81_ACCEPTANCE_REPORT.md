# Phase 8.1 — Standalone Distribution Closure (`v1.0.0-rc2`)

**Updated:** 2026-12-25  
**Current Disk:** `48 GiB / 460 GiB` free (`+18 GiB` above the `30 GiB` reserve)  
**Managed Runtime Root:** `~/Library/Application Support/MyGent/` (**`5.5G`** total)  
**DMG Artifact:** `dist/MyGent-1.0.0-rc2-arm64.dmg` (`3.2 MB`, SHA-256 `7145ed5f1276ccf156f84e687f397fb62cbc1715ea230b9c5892f6b0a0a468d7`, ad-hoc local signature)

## Technical Blockers Resolved

### 1. Standalone Managed Runtimes (Zero Homebrew / Zero Developer Python)
Installed directly under `~/Library/Application Support/MyGent/` without modifying any existing environment or Homebrew installation:
- **Standalone `uv 0.14.0`** (`bin/uv`, `bin/uvx`, SHA-256 verified against Astral release `.sha256`; `otool -L` confirms system frameworks/dylibs only).
- **Managed Python `3.12.16`** (`python/cpython-3.12.16-macos-aarch64-none/`, `70M`).
- **Managed `backend/.venv`** (`26M`, `22` locked packages from `uv.lock`).
- **Isolated inference tools** (`tools/`, `2.3G`; `cache/uv`, `1.8G`):
  - `mflux==0.25.0`
  - `mlx-lm==0.32.2`
  - `mlx-vlm==0.8.6`
- **Managed `audio-env/.venv`** (`1.2G`, `98` pinned packages from `audio-env/requirements.lock` + `worker.py`).
- **Standalone `llama.cpp b13710`** (`llama-cpp/`, `44M`, MIT license, SHA-256 `b7230e12bf630c17c6a152aed77c5c9f9e2e154203013c0e54d5c1be7febb55d`, symlinked `llama-mtmd-cli` and `llama-cli` into `bin/`; links only to `@rpath` libs + Apple system libs).
- **Code wiring:** Centralized `managed_home()` / `managed_bin_dir()` in `studio/adapters/sdk.py`; updated `mflux.py`, `mlx_agents.py`, `audio.py`, `processor.py`, `assembler.py`, `api/app.py`, `scripts/bootstrap_mygent.sh`, and `BackendManager.swift` to resolve from `MYGENT_HOME/bin` and `MYGENT_HOME/audio-env` first.

### 2. Verified LGPL-Compatible Static FFmpeg 7.1.1 with VideoToolbox
Built from official `ffmpeg.org` tarball (`ffmpeg-7.1.1.tar.xz`, SHA-256 `733984395e0dbbe5c046abda2dc49a5544e7e0e1e2366bba849222ae9e3a03b1`) using Apple clang 21.0.0:
- Flags: `--disable-gpl --disable-nonfree --disable-version3 --disable-shared --enable-static --disable-autodetect --enable-neon --enable-videotoolbox --enable-audiotoolbox --enable-zlib --enable-bzlib --enable-iconv --enable-protocol=file,pipe`
- License verified (`ffmpeg -L`): **GNU Lesser General Public License (LGPL) version 2.1 or later**.
- Encoders verified: `h264_videotoolbox`, `hevc_videotoolbox`, `prores_videotoolbox` (**zero** `libx264` / `libx265`).
- Dependencies verified (`otool -L` on both `20M` static binaries `bin/ffmpeg` and `bin/ffprobe`): **100% exclusively Apple system frameworks/dylibs** (`VideoToolbox`, `AudioToolbox`, `CoreMedia`, `CoreVideo`, `CoreFoundation`, `Security`, `CoreAudio`, `CoreServices`, `libiconv`, `libbz2`, `libz`, `libSystem`).
- `backend/src/studio/video/assembler.py` now defaults `MYGENT_VIDEO_ENCODER` to `h264_videotoolbox` on macOS (`sys.platform == "darwin"`).

### 3. Real End-to-End Production Workflow (Homebrew Excluded from `PATH`)
Executed with `PATH="$HOME/Library/Application Support/MyGent/bin:/usr/bin:/bin:/usr/sbin:/sbin"` and `HF_HUB_OFFLINE=1`:
- `bootstrap_mygent.sh --check` → `CHECK_OK=YES` (`UV_MANAGED=YES`, `PYTHON_MANAGED=YES`, `MFLUX_PRESENT=YES`, `MLX_LM_PRESENT=YES`, `MLX_VLM_PRESENT=YES`, `AUDIO_ENV_PRESENT=YES`, `FFMPEG_MANAGED=YES`).
- All **10/10** `discover_local_runtimes()` probes resolved strictly under `~/Library/Application Support/MyGent/bin/` (zero `/opt/homebrew`, zero `~/.local/`).
- `GET /health` → `{"status":"ok","version":"0.1.0","schema_version":10}`
- **Image (`z-image-turbo-q4`, `512×512`):** `POST /jobs/generate` → `52951a11-e5e8-40fe-b0f6-f6f3127ffb09` → **`succeeded df49acec-4cd9-483b-be64-966a60c12653`** (`227,637 B`, fetched via `GET /assets/{id}/file`).
- **Audio (`kokoro-82m-bf16` via managed `audio-env`):** `voiceover.wav` (`24000 Hz`, `3.55s`, `170,444 B`, `15.28s`).
- **Video (managed LGPL `ffmpeg 7.1.1` + default `h264_videotoolbox` + `mov_text` subtitles + managed `ffprobe 7.1.1`):** `no_homebrew_campaign.mp4` (`720×1280`, `3.0s`, `30.0 fps`, `h264`/`aac` `48000 Hz`, `644,644 B`, `1.16s`, SHA-256 `a768bde652b8e1540eed181cce1960cbea2aa864b93d68bdb8e304ce786b05fe`).

## Regression Tests
- Backend: **`79 passed, 1 skipped, 1 warning`** (`21.28s`; skip = opt-in `STUDIO_RUN_REAL_MODEL_TESTS=1`, warning = upstream `StarletteDeprecationWarning`).
- Swift: **`5 passed, 0 failures`** (`0.010s`, including rebuild of updated `BackendManager.swift`).

## Remaining External / Non-Technical Blockers
1. **Clean-Mac VM verification:** Not performed (no clean non-developer macOS arm64 VM available in this environment).
2. **Developer ID signing & notarization:** Supply `CODESIGN_IDENTITY` and `NOTARY_PROFILE` before public launch (`v1.0.0-rc2` is ad-hoc signed locally).
3. **Owner visual/listening review:** Interactive review of `outputs/phase68/`, `phase65b/`, `phase67e/` review packs and VoiceOver accessibility verification remain owner-pending.
