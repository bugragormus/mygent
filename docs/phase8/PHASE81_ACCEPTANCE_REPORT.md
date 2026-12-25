# Phase 8.1 — Standalone Distribution Closure (`v1.0.0-rc2`)

## Delivered & Verified
- **`dist/MyGent-1.0.0-rc2-arm64.dmg` (`3.2 MB`, SHA-256 `21db6fd6afdbad33aa23f98e3f3470260119a3b6d6d63b99ef457e58f3668848`)** — `codesign --verify --deep --strict` → **`valid on disk`** (ad-hoc local signature).
- **Bundled `Contents/Resources/`:**
  - `AppIcon.icns` (`1.2 MB`, generated from `brand/mygent-icon.svg`)
  - `bootstrap_mygent.sh` (`--check`, `--install`, `--repair`, `--uninstall` preserving `~/.cache/huggingface/hub`)
  - `backend/` (`src/`, `pyproject.toml`, `uv.lock`)
  - `THIRD_PARTY_NOTICES.md`
- **Native Setup Wizard:** [FirstLaunchSetupView.swift](file:///Users/bugragormus/Desktop/business/mygent/desktop/Sources/CreatorStudioApp/Features/FirstLaunchSetupView.swift) integrated under sidebar `Runtime Setup` / `Kurulum`.
- **Isolated Bootstrapper Test:** Verified `--check`, `--install`, and `--uninstall` in an isolated temp `MYGENT_HOME` (`BOOTSTRAP_LIFECYCLE_OK`). Zero model weights redownloaded.

## Remaining External / Manual Blockers
1. **Clean-Mac VM verification:** **NOT performed** (no clean macOS arm64 VM available in this environment).
2. **Standalone `uv` / Python / `mflux` / `ffmpeg` wheel download:** Requires explicit owner approval before first-run network installation in a clean environment.
3. **FFmpeg 9.1 GPL compliance:** System Homebrew FFmpeg includes `--enable-gpl --enable-libx264 --enable-libx265`; switching to an LGPL build or Apple `AVFoundation`/`VideoToolbox` encoder is required before bundling FFmpeg inside a closed-source commercial app.
4. **Developer ID signing & notarization:** Supply `CODESIGN_IDENTITY` + `NOTARY_PROFILE` before public launch.
