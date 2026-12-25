# Phase 8.1 — Consolidated Runtime Download Approval Request

> **Zero runtime wheels were downloaded during this closure check.** Measurements below reflect actual local isolated runtime sizes on Apple Silicon (`arm64`).

| Component | Source / Pin | Measured Installed Size | License | Redistribution |
|---|---|---:|---|---|
| Standalone `uv` | `astral-sh/uv` (arm64-apple-darwin) | ~35 MB | Apache-2.0 / MIT | Allowed |
| Managed CPython 3.12 | `python-build-standalone` (`3.12.16`) | ~65 MB | PSF License | Allowed |
| Backend FastAPI Env | `backend/uv.lock` (32 packages) | **36 MB** | MIT / BSD | Allowed |
| `mflux` Tool Env | `mflux 0.25.0` | **1.1 GB** | MIT | Allowed |
| `mlx-lm` Tool Env | `mlx-lm` | **405 MB** | MIT | Allowed |
| `mlx-vlm` Tool Env | `mlx-vlm` | **798 MB** | MIT | Allowed |
| Audio Tool Env | `audio-env/requirements.lock` (98 pkgs) | **1.2 GB** | MIT | Allowed |
| **Total Runtime Footprint** | — | **~3.64 GB** *(peak unpack ~5.5 GB)* | — | — |

## LGPL FFmpeg Distribution Plan
- **Current system FFmpeg 9.1:** GPL (`--enable-gpl --enable-libx264 --enable-libx265`) — **cannot** be bundled into a closed-source commercial app.
- **Compliant path implemented in `assembler.py`:** Added `MYGENT_VIDEO_ENCODER=h264_videotoolbox` using Apple's native hardware H.264 encoder (no `libx264` dependency), allowing drop-in pairing with an LGPL-only FFmpeg build (`--disable-gpl --enable-videotoolbox`).

## Auto-Presentation of Setup Wizard (Implemented & Verified in Code)
- `ContentView.swift` now automatically selects `.setup` (`FirstLaunchSetupView`) on launch when the backend is unreachable **and** `~/Library/Application Support/MyGent/backend/.venv/bin/python` does not exist.

## Remaining Blockers Requiring Approval / External Hardware
1. Explicit owner approval to download **~3.64 GB** of pinned runtimes into a clean test prefix (zero model downloads).
2. Real `h264_videotoolbox` render verification (will test immediately next!).
3. Clean-Mac (non-developer arm64) VM verification + Apple Developer ID / notarization.
