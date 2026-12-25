# Phase 5.1 — Interactive Native macOS UI Verification (V5)

**Status:** **BLOCKED** (macOS Screen Recording TCC permission denied in non-interactive environment)

## Automated Checks Performed
- Release build & app bundle packaging (`./scripts/package_app.sh`): **PASS** (`10.27s`, `dist/Local AI Creator Studio.app`)
- Swift unit tests (`cd desktop && swift test`): **5 passed, 0 failed in 0.010s**
  - `testDecodeModelRecordAndCommercialStatus`
  - `testDecodePhase4DTOsAndThemeTokens`
  - `testDecodePhase5GraphWorkflowAndNodeParams`
  - `testDecodeSystemInfoAndWorkflowEnvelope`
  - `testLoopbackURLGuardRejectsRemoteHost`
- WCAG 2.1 contrast audit (verified in Phase 4.1): **18/18** Dark & Light pairs pass AA or AAA (`4.93:1`–`17.16:1`).
- Native UI additions in Phase 5.1 (`f0fb064`): `importJSON()` (`NSOpenPanel`), `pasteNodes()`, and Inspector buttons for `Import JSON` / `Paste` in `VisualWorkflowStudioView.swift`.

## TCC Permission Probe Output (2026-12-25)
- `osascript -e 'tell application "System Events" to get name of first process'` → `loginwindow`
- `screencapture -x /tmp/mygent_tcc_test.png` → **`could not create image from display`** (exit 1)

Because Screen Recording permission is denied, **no screenshots were captured or fabricated**. Interactive visual inspection across the 11 workspaces remains **`BLOCKED`** until executed in an interactive desktop session with Screen Recording enabled.

## Manual Verification Checklist (Required for Final Visual Sign-Off)
1. Grant **Screen Recording** and **Accessibility** permissions if running automated capture.
2. Launch `dist/Local AI Creator Studio.app` with local backend.
3. Inspect all 11 workspaces in **Dark** and **Light** appearances at `1440 × 900`:
   Overview, Projects, Characters, Image Studio, Production, Agent Studio, Workflows, Quality Lab, Model Hub, Assets, Settings.
4. Resize window to minimum `1000 × 680` and verify sidebar/inspector resizing and no text clipping.
5. Switch language between **EN** and **TR**.
6. Test `Workflows` canvas: drag nodes, connect ports, marquee select, copy/paste, undo/redo, JSON export & `NSOpenPanel` import.
7. Verify loading, empty, offline, error, active generation, and cancel states.
8. Verify VoiceOver labels and keyboard focus order.
