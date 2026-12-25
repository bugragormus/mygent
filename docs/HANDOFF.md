# Handoff — MyGent (Local AI Creator Studio)

**Updated:** 2026-12-25  
**Phase Status:** **Phase 8.1 Closure (Guided Bootstrapper — `v1.0.0-rc2`) COMPLETE** — stopping cleanly before public launch.  
**Branch / Remote:** `main` → `https://github.com/bugragormus/mygent.git`

## `v1.0.0-rc2` Summary
- **DMG:** `dist/MyGent-1.0.0-rc2-arm64.dmg` (`3.2 MB`, SHA-256 `7145ed5f1276ccf156f84e687f397fb62cbc1715ea230b9c5892f6b0a0a468d7`, ad-hoc signed locally).
- **Bundled resources:** `AppIcon.icns`, `bootstrap_mygent.sh`, `backend/` (`src`, `pyproject.toml`, `uv.lock`), `THIRD_PARTY_NOTICES.md`.
- **Native UI:** `FirstLaunchSetupView.swift` under sidebar `Runtime Setup` (auto-presented when backend unreachable and managed Python missing).
- **Isolated clean-prefix backend verified:** Fresh `cpython-3.12.16-macos-aarch64-none` (`21.7 MiB`) + isolated `backend/.venv` installed into `/tmp/mygent-clean-prefix-test` (`107 MB` total, `DISK_BEFORE=50 GiB`, `DISK_PEAK=50 GiB`, `51 GiB` free after cleanup).
- **Live isolated workflow verified (`HF_HUB_OFFLINE=1`):** `/health` (`schema_version: 10`), unauthenticated `/models` `401`, real `z-image-turbo-q4` job `7b0c45e5-8edb-40cc-8219-8cc65efd0347` → `succeeded e11f78bc-c910-44c3-9920-1d6a46d1da59`, `--repair` OK, `--uninstall` preserved `~/.cache/huggingface/hub`.
- **LGPL encoder path verified:** `MYGENT_VIDEO_ENCODER=h264_videotoolbox` (`720×1280`, `2.0s`, `0.67s`, `1,540,891 B`).
- **Regression tests:** Backend `79 passed, 1 skipped, 1 warning` (`19.06s`), Swift `5/5 passed` (`0.010s`).
- **Remaining blockers:** clean-Mac VM test not performed, `uv`/`mflux`/LGPL-only FFmpeg not yet bundled for zero-Homebrew clean Macs, `CODESIGN_IDENTITY` + `NOTARY_PROFILE` required for public distribution.
