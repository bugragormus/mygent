# Handoff — MyGent (Local AI Creator Studio)

**Updated:** 2026-12-25  
**Phase Status:** **Phase 6.6B (Local Audio & Voice Studio) — `CONDITIONAL`** (technical, real-inference & resource acceptance PASSED; **Audio Studio UI visual acceptance & subjective listening quality are `OWNER REVIEW REQUIRED`**).  
**Branch / Remote:** `main` → `https://github.com/bugragormus/mygent.git`

## Installed Models (All Outside Git, SHA-256 Verified)
1. `z-image-turbo-q4` (`Apache-2.0`, `5.50 GB`, `f427e257...`)
2. `flux2-klein-4b-q4` (`Apache-2.0`, `4.30 GB`, `794cd159...`)
3. `qwen3-4b-4bit` (`Apache-2.0`, `2.12 GB`, `4dcb3d10...`)
4. `qwen25-vl-7b-4bit` (`Apache-2.0`, `5.27 GB`, `fdcc572e...`)
5. `photoagent-ugc-reward-7b-gguf` (`MIT`, `5.159 GiB`, `d62a7a64...`)
6. `seedvr2-3b` (`Apache-2.0`, `6.784 GiB`, `09ced710...`)
7. **`kokoro-82m-bf16`** (`Apache-2.0`, **`327 MB`**, `a71e4d38...`, 6 EN presets)
8. **`chatterbox-mtl-v3`** (`MIT`, **`3.0 GB`**, `5bb1f6ee...`, TR + EN + 21 langs + ref conditioning)

## Disk & Tests
- **Free disk:** **`68 Gi / 460 Gi`** (`85%` used) · `audio-env`: `1.2 GB` · `outputs/audio-verification`: `21 MB`.
- **Backend pytest:** **`62 passed, 1 skipped, 1 warning`**
- **Swift tests:** **`5 passed, 0 failed in 0.011s`**
- **Release `.app`:** `dist/Local AI Creator Studio.app` (`15.56s`, `RELEASE_SIGNED_OK`)

## Real Audio Matrix (`docs/phase6/evidence/phase66b_audio_verification.json`)
- Kokoro `af_heart` EN: `6.95s` / `1.88s` (**`RTF=0.270`**)
- Kokoro `am_adam` EN: `6.17s` / `1.50s` (**`RTF=0.242`**)
- Chatterbox TR (diacritics + date + `₺1.250`): `11.60s` / `5.86s` (**`RTF=0.505`**)
- Chatterbox mixed TR-EN: `4.44s` / `2.35s` (**`RTF=0.529`**)
- Chatterbox EN: `4.32s` / `2.04s` (**`RTF=0.473`**)
- Chatterbox synthetic-ref conditioning: `5.90s` / `4.38s` (**`RTF=0.743`**)
- 2-speaker EN dialogue (`FFmpeg concat`): `13.47s` · MP3 export TR: `11.60s` (`172 KB`)

## Owner Review Required
- Listen to samples in **`outputs/audio-verification/`** (checklist: `docs/phase6/AUDIO_QUALITY_EVALUATION.md`).
- Review the new native **Audio Studio** workspace (`SidebarSection.audio`).
