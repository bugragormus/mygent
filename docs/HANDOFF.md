# Handoff — MyGent (Local AI Creator Studio)

**Updated:** 2026-12-25  
**Phase Status:** **Phase 8.1 (Guided Bootstrapper — `v1.0.0-rc2`) COMPLETE** — stopping cleanly before public launch.  
**Branch / Remote:** `main` → `https://github.com/bugragormus/mygent.git`

## `v1.0.0-rc2` Summary
- **DMG:** `dist/MyGent-1.0.0-rc2-arm64.dmg` (`3.2 MB`, SHA-256 `21db6fd6afdbad33aa23f98e3f3470260119a3b6d6d63b99ef457e58f3668848`, ad-hoc signed locally).
- **Bundled resources:** `AppIcon.icns`, `bootstrap_mygent.sh`, `backend/` (`src`, `pyproject.toml`, `uv.lock`), `THIRD_PARTY_NOTICES.md`.
- **Native UI:** `FirstLaunchSetupView.swift` under sidebar `Runtime Setup`.
- **Isolated live backend verified:** `uv sync --frozen` (`22` pkgs, `1.95s`, `47 MB` prefix), Uvicorn `/health` (`schema_version: 10`), `--repair` OK, `--uninstall` preserved `~/.cache/huggingface/hub`.
- **LGPL encoder path verified:** `MYGENT_VIDEO_ENCODER=h264_videotoolbox` (`720×1280`, `2.0s`, `0.67s`).
- **Remaining blockers:** clean-Mac VM test, LGPL-only FFmpeg binary (if bundling), `CODESIGN_IDENTITY` + `NOTARY_PROFILE` for public distribution.
