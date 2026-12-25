# Phase 6.5A — Native Video Studio Design Specification (`M5`)

Preserves the Phase 4 **Graphite Black & Electric Violet** design system (`DesignSystem/Theme.swift`, `Components.swift`). **Design spec only — no fake controls implemented before real inference succeeds.**

## Workspace Layout (`SidebarSection.video`)
- **Left Panel (Composer):**
  - Mode segmented control: `Text-to-Video` / `Image-to-Video` (I2V enabled only when selected model declares `image-to-video`).
  - Reference image picker (for I2V, linked from Asset Library).
  - Motion prompt + optional negative prompt.
  - Model selector, Resolution presets (`480p` / safe bounds), Aspect ratio, Frame count (bounded), FPS (`16` / `24`), Seed, Inference steps.
  - Live resource estimate (`free_disk_gb`, `memory_free_pct`).
- **Center Canvas:**
  - Native **AVKit** `VideoPlayer` preview with deterministic playback controls.
  - Empty, loading (indeterminate if runtime gives no step callbacks), offline, unavailable, and error states.
- **Right Inspector:**
  - Video metadata (dimensions, frame count, FPS, duration, codec, bytes, SHA-256, parent asset ID).
  - License badge & commercial export gate.
  - Human approval & Export actions.
- **Bottom Strip:** Queue, cancel button, and video asset history.
