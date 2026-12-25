# Phase 6 — Native Enhancement Studio (`M3.4`)

Implemented in `desktop/Sources/CreatorStudioApp/Features/EnhancementStudioView.swift` and wired into `SidebarSection.enhancement` in `ContentView.swift` preserving the Phase 4 Graphite & Electric Violet design system.

## Features
- Left: Source asset picker with real thumbnails, dimensions, and model IDs.
- Center: Original & Enhanced side-by-side preview cards displaying actual resolution, model ID, and pinned revision.
- Right: Resolution presets (`1024 / 1536 / 2048 / 2160 px`), Softness slider (`0.0–1.0`), Quantization (`4-bit` / `8-bit`), Low-RAM toggle, Seed stepper, and **`Enhance with SeedVR2 3B`** button wired to `POST /assets/{id}/upscale`.
- Original assets are never overwritten; enhanced assets inherit license policy and reset `approved=false`.
