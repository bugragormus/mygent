# MyGent v1.0.0-rc1 — Release Notes & User Quick Start

## What's Included in v1.0.0-rc1
- **Native macOS SwiftUI Workstation:** Graphite Black & Electric Violet design system, EN/TR localization, Dark/Light/System appearance.
- **Image Studio & Enhancement:** Z-Image Turbo Q4, FLUX.2 Klein 4B Q4 (T2I, edit, multi-reference), SeedVR2 3B super-resolution, optional experimental `ChatR Omni 2.1` (`research-only`, commercial export blocked `403`).
- **Reference-First Character Production:** Consistent fictional characters without requiring LoRA training; optional Dataset Studio, hardened `.safetensors` LoRA Registry, and live Training Readiness panel.
- **Audio & Voice Studio:** Local Kokoro 82M BF16 (English) and Chatterbox Multilingual V3 (Turkish, English + 21 languages) with native `AVAudioPlayer` waveform playback and `24/48 kHz` WAV/MP3 export.
- **Deterministic Video Studio:** FFmpeg 9.1 Ken Burns motion, multi-scene concat, audio mixing, UTF-8 Turkish SRT `mov_text` subtitles, `9:16` / `1:1` / `16:9` MP4 export, and native `AVKit` preview.
- **Unified Autonomous Production:** 5 reusable workflow templates, `<think>`-safe Qwen3 4B/8B script planning, combined image+audio+video human approval, and SHA-256-verified safe ZIP campaign packager.

## Quick Start
1. Ensure macOS arm64 (Apple Silicon), **24 GB unified memory recommended**, and **>= 30 GiB free disk** beyond installed models.
2. Start the local loopback backend (`127.0.0.1`) or launch `MyGent.app` from the DMG.
3. Open **Settings** to confirm backend connection and Keychain session token.
4. Open **Model Hub** to verify local runtime availability and installed pinned models.
5. **Known Pre-Release Limitation:** This RC build is **ad-hoc signed locally**. Public distribution requires Developer ID signing, Apple notarization, and clean-Mac verification.
