# Phase 4.1 — Screenshot Index

**Date:** 2026-12-25  
**Target Directory:** `docs/phase4/screenshots/`

## Status
Automated screenshot capture could **not** run in this session because macOS denied both Accessibility (`osascript` error `-1719`) and Screen Recording (`screencapture: could not create image from display`). **Zero fabricated screenshots exist.**

## Manual Capture Instructions
To complete visual sign-off:
1. Optional: grant your terminal app **Screen Recording** and **Accessibility** under *System Settings → Privacy & Security* if you want an agent to automate captures in a future session.
2. Start backend: `./scripts/dev.sh`
3. Launch app: `open "dist/Local AI Creator Studio.app"`
4. Resize window to **`1440 × 900`**, capture each of the 11 sections in **Dark** and **Light** (`Settings → Appearance`):
   - `overview`, `projects`, `characters`, `image-studio`, `production`, `agent-studio`, `workflows`, `quality-lab`, `model-hub`, `assets`, `settings`.
5. Repeat spot checks at **`1000 × 680`** and with **`Settings → Language → Türkçe`**.
6. Verify empty, error (offline banner), and active generation states.
