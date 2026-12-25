# Phase 8.1 — Standalone Distribution Closure (`v1.0.0-rc2`)

**Updated:** 2026-12-25  
**Current Disk:** `51 GiB / 460 GiB` free (`+21 GiB` above the `30 GiB` reserve)  
**DMG Artifact:** `dist/MyGent-1.0.0-rc2-arm64.dmg` (`3.2 MB`, SHA-256 `7145ed5f1276ccf156f84e687f397fb62cbc1715ea230b9c5892f6b0a0a468d7`, ad-hoc local signature via `codesign --verify --deep --strict`)

## Delivered & Verified
- **Bundled `Contents/Resources/`:**
  - `AppIcon.icns` (`1.2 MB`, generated from `brand/mygent-icon.svg`)
  - `bootstrap_mygent.sh` (`--check`, `--install`, `--repair`, `--uninstall` preserving `~/.cache/huggingface/hub`)
  - `backend/` (`src/`, `pyproject.toml`, `uv.lock`)
  - `THIRD_PARTY_NOTICES.md`
- **Native Setup Wizard:** [FirstLaunchSetupView.swift](file:///Users/bugragormus/Desktop/business/mygent/desktop/Sources/CreatorStudioApp/Features/FirstLaunchSetupView.swift) under sidebar `Runtime Setup` / `Kurulum`; auto-presented on launch when backend is unreachable and managed Python is missing.
- **Isolated Clean-Prefix Bootstrap Installation (Backend):**
  - Installed fresh managed `cpython-3.12.16-macos-aarch64-none` (`21.7 MiB`) + isolated `backend/.venv` using **only** `dist/Local AI Creator Studio.app/Contents/Resources/` into `/tmp/mygent-clean-prefix-test`.
  - Prefix footprint: **`107 MB`** (`backend/.venv` `19M`, `uv-cache` `21M`, `uv-python` `66M`).
  - Peak disk impact: `DISK_BEFORE_GIB=50` → `DISK_PEAK_GIB=50` (well within the `30 GiB` free disk reserve).
  - `ISOLATED_IMPORT_OK`.
- **Live Isolated Backend & Real Production Workflow (`HF_HUB_OFFLINE=1`, `127.0.0.1:18765`):**
  - `GET /health` → `{"status":"ok","version":"0.1.0","schema_version":10}`
  - Unauthenticated `GET /models` → `HTTP 401`
  - Authenticated `GET /models` → `MODELS_COUNT=7`
  - Real `z-image-turbo-q4` generation (`512×512`) using existing cached weights: `JOB_ID=7b0c45e5-8edb-40cc-8219-8cc65efd0347` → `JOB_FINAL=succeeded e11f78bc-c910-44c3-9920-1d6a46d1da59`
- **Lifecycle Verification:**
  - `--repair`: `VENV_PRESENT=YES`, `BACKEND_SYNCED=/tmp/mygent-clean-prefix-test/backend`, `REPAIR_OK=YES`.
  - `--uninstall`: `UNINSTALL_OK=YES`, `BACKEND_REMOVED=YES`, `HF_CACHE_PRESERVED=YES` (`~/.cache/huggingface/hub` untouched).
  - Temp prefix cleaned up (`/tmp/mygent-clean-prefix-test` removed).
- **LGPL-Compatible Video Encoder Path:**
  - `MYGENT_VIDEO_ENCODER=h264_videotoolbox` implemented in `backend/src/studio/video/assembler.py` and verified on real output (`720×1280`, `2.0s`, `h264`, `0.67s`, `1,540,891 B`), removing the runtime dependency on GPL `libx264`.
- **Regression Suites:**
  - Backend: **`79 passed, 1 skipped, 1 warning`** (`19.06s`; skip = opt-in `STUDIO_RUN_REAL_MODEL_TESTS=1`, warning = upstream `StarletteDeprecationWarning`).
  - Swift: **`5 passed, 0 failures`** (`0.010s`).

## Remaining External / Manual Blockers
1. **Clean-Mac VM verification:** **NOT performed** (no clean non-developer macOS arm64 VM available in this environment).
2. **Zero-Homebrew dependency bundling:** The isolated clean-prefix test verified the bundled backend venv & managed Python cleanly, but still relied on `/opt/homebrew/bin/uv` and the existing `mflux` binary on `PATH` for the `z-image-turbo-q4` subprocess. Full zero-Homebrew distribution requires bundling or downloading standalone `uv` and inference runtimes (`mflux`, `mlx-lm`, `mlx-vlm`, `mlx-audio`, `llama.cpp`).
3. **FFmpeg 9.1 GPL compliance (if bundled):** Installed Homebrew FFmpeg 9.1 includes `--enable-gpl --enable-libx264 --enable-libx265`. Although `h264_videotoolbox` avoids `libx264`, shipping FFmpeg inside a closed-source commercial DMG requires either a verified LGPL-only build (`--disable-gpl --enable-videotoolbox`, not downloaded yet) or leaving system FFmpeg external.
4. **Developer ID signing & notarization:** Supply `CODESIGN_IDENTITY` and `NOTARY_PROFILE` before public launch; `v1.0.0-rc2` is ad-hoc signed locally.
5. **Owner visual/listening review:** Interactive review of `outputs/phase68/`, `phase65b/`, `phase67e/` packs and VoiceOver accessibility verification remain owner-pending.
