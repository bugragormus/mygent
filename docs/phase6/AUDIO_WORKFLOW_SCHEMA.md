# Phase 6.6A — Audio Agent & Workflow Schema (`M7`)

## Configurable Audio Agents (Agent Studio Templates)
- `Script Writer` (existing `Qwen3-4B-4bit`)
- `Voice Director` (language, pacing, tone selection)
- `Narration Producer` (routes EN → Kokoro, TR/expressive → Chatterbox)
- `Dialogue Producer` (multi-segment speaker assembly via FFmpeg)

## Typed Workflow Nodes (Phase 6.6B — Only After Real Inference Succeeds)
- `script_generation` (`TEXT` → `TEXT`)
- `text_to_speech` (`TEXT` + optional `VOICE` → `AUDIO`)
- `dialogue_generation` (`TEXT` → `AUDIO`)
- `audio_concatenate` (`AUDIO[]` → `AUDIO`, deterministic FFmpeg)
- `audio_normalize` (`AUDIO` → `AUDIO`, deterministic FFmpeg `loudnorm`)
- `audio_export` (`AUDIO` → `AUDIO`, SQLite-validated output)

## Unified UGC Campaign Template (Video-Independent)
`Brief` → `Qwen3 Plan` → `Z-Image Gen` → `Qwen2.5-VL QA` → `PhotoAgent Aesthetic` → `SeedVR2 Upscale` → `Script Writer` → `Voice Profile` → `Local TTS` → `FFmpeg Normalize` → `Human Approval` → `Image + Audio Asset Delivery`
