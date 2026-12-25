# Phase 5 — Remaining Issues

**Date:** 2026-12-25

1. **`tpl-quality-retry` Output Summary String:** `n6` (`asset_output`) receives the `review` dict payload via `n4.true` (`PortType.ANY`), so its summary printed `Output asset {'id': '` instead of extracting `payload['asset_id']` (non-blocking cosmetic bug).
2. **Graph JSON Import File Picker & Marquee Selection:** Canvas currently supports Export JSON, pan/zoom/fit, drag, snap, connect, undo/redo, copy/duplicate/delete, and minimap; marquee box-selection and `NSOpenPanel` JSON import can be added in Phase 6 polish.
3. **Interactive GUI Verification (Phase 4.1 + Phase 5):** Automated macOS Accessibility/Screen Recording capture remains blocked by TCC permissions (`-1719` / `could not create image from display`). No screenshots fabricated.
4. **Deferred Optional Models:** `ChatR Omni 4-bit`, `PhotoAgent UGC 7B GGUF`, `SeedVR2 3B`, `Z-Image Turbo Q6`.
5. **M6 Commercial Distribution:** Developer ID signing/notarization and embedded Python runtime bundling remain deferred.
