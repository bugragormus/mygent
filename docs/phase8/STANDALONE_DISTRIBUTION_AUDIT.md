# MyGent `v1.0.0-rc1` — Final Standalone Distribution Audit

**Audit Date:** 2026-12-25  
**Verdict:** **NOT YET STANDALONE-DISTRIBUTABLE (UI-Only Shell)** — honest release audit below.

## 1. What Was Verified
- **Swift binary library linkage (`otool -L`):** `CreatorStudioApp` (`8.2 MB`) links **100% exclusively to Apple system frameworks** (`/System/Library/Frameworks/*` and `/usr/lib/*`). Zero Homebrew `.dylib` dependencies in the Swift executable.
- **Hardcoded developer path removed (FIXED):** Removed `"/Users/bugragormus/Desktop/business/mygent"` from `WorkspaceViews.swift:260` (now user-configured `@AppStorage("mygent.backendRepoRoot")`).
- **Hardcoded `uv` path generalized (FIXED):** `BackendManager.swift` now probes `/opt/homebrew/bin/uv`, `/usr/local/bin/uv`, and `~/.local/bin/uv`.
- **`Info.plist` metadata aligned (FIXED):** Updated `CFBundleName` to `MyGent`, `CFBundleDisplayName` to `MyGent — Local AI Creator Studio`, and `CFBundleShortVersionString` to `1.0.0-rc1`.
- **Clean-Mac VM verification:** **NOT PERFORMED** (no clean macOS VM available in this environment).

## 2. Unresolved Standalone Blockers (Required Before Public Release)
1. **Empty `Contents/Resources/` — backend & runtimes NOT embedded:**
   - The `1.9 MB` DMG contains **only** the SwiftUI client binary (`CreatorStudioApp`).
   - It does **not** bundle Python 3.12, FastAPI backend, `mflux 0.25.0`, `mlx-lm`, `mlx-vlm`, `audio-env` (`mlx-audio`), `llama-mtmd-cli`, or `ffmpeg`.
   - A new user without Homebrew/Python/uv and the repository **cannot** run local inference from the DMG alone.
2. **FFmpeg 9.1 GPL license (`--enable-gpl --enable-libx264 --enable-libx265`):**
   - Installed Homebrew FFmpeg is GPL-licensed; it **cannot** be bundled into a closed-source commercial app without GPL compliance, switching to an LGPL build, or replacing MP4 encoding with Apple `AVFoundation` / `VideoToolbox`.
3. **No bundled app icon (`.icns`) or first-launch runtime bootstrapper:**
   - `brand/mygent-icon.svg` exists but is not yet compiled into `Contents/Resources/AppIcon.icns`.
4. **Ad-hoc signature only (not Developer ID notarized):**
   - Gatekeeper will warn/block launch on other Macs until signed with `CODESIGN_IDENTITY` and notarized via `NOTARY_PROFILE`.

## 3. Owner Actions Required
1. Decide distribution strategy: (a) **Self-contained installer** bundling Python/wheels + LGPL FFmpeg or AVFoundation encoder, or (b) **Guided bootstrapper** installing isolated runtimes into `~/Library/Application Support/MyGent/` on first launch.
2. Supply Apple Developer ID certificate (`CODESIGN_IDENTITY`) and notarization profile (`NOTARY_PROFILE`).
3. Perform clean-Mac (non-developer arm64) install, launch, model download, campaign execution, and uninstall test.
4. Approve pricing, licensing terms, and public hosting before removing pre-release notices from `website/index.html`.
