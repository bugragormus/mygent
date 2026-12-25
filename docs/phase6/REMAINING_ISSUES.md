# Phase 6.2 & 6.3 — Remaining Issues & Deferred Items

1. **Deferred Models (not approved for download):** `ChatR-Omni-Image-2.1-Uncensored-MLX-4bit` (`research-only`), `Z-Image Turbo Q6`, `SeedVR2 7B`, Video models, LoRA training.
2. **Extended Stability Benchmark:** Previously stopped 60-minute soak was not restarted silently; separate approval required for a multi-hour 6-model soak.
3. **Interactive Automated Screenshots / VoiceOver:** Project owner manually tested and approved the UI (**`USER-VERIFIED`**); automated `screencapture` / VoiceOver remains unverified due to macOS TCC.
4. **Non-blocking warning:** `StarletteDeprecationWarning` (`httpx` in `TestClient`).
5. **macOS `codesign` detritus:** If Finder attaches extended attributes to `dist/*.app`, run `xattr -cr` before `codesign`.
