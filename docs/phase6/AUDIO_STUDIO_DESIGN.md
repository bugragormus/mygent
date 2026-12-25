# Phase 6.6A — Native Audio Studio Design Specification (`M5`)

Preserves the Phase 4 **Graphite Black & Electric Violet** design system with full **TR / EN** localization. **Spec only — zero fake controls before real inference succeeds.**

## Layout (`SidebarSection.audio`)
- **Left (Script Composer & Voice Library):**
  - Multiline script editor, character count, language selector (`EN` / `TR`), script templates, segmentation, dialogue speaker tags.
  - Voice preset browser, saved `voice_profiles`, authorized reference audio import (with mandatory consent checkbox), character-to-voice assignment.
- **Center (Audio Preview & History):**
  - Real **AVFoundation** (`AVAudioPlayer`) playback with play/pause/seek/volume.
  - Real waveform decoded from generated WAV/PCM samples (no simulated waveforms).
  - Side-by-side take comparison & generation history.
- **Right (Inspector):**
  - Exposes **only** parameters supported by selected model (Model, Language, Voice, Speed, Emotion/Style, Seed, Sample Rate, Output Format `WAV`/`MP3`).
  - Queue, Cancel, Save to Asset Library, Export with inherited license gate.
  - Empty, loading (indeterminate when no step callbacks), offline, unavailable, and error states.
