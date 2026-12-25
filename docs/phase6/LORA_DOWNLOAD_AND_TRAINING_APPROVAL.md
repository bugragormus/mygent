# Phase 6.7A — Download & Training Approval Package (`M17–M18`)

**Current Free Disk:** `68 Gi / 460 Gi` (`>= 25 GiB` reserve; recommend `>= 30 GiB` reserve during training checkpoints).

## 1. Required Downloads
- **Base models:** **NONE REQUIRED** (reuse installed `z-image-turbo-q4` & `flux2-klein-4b-q4`, both Apache-2.0).
- **External LoRA weights / extra identity embedding models:** **NONE** (deferred).
- **New training runtime dependencies:** **NONE** (`mflux-train` & training adapters are already installed in `mflux 0.25.0`).

## 2. Proposed Minimal Training Smoke Test (Awaiting Explicit Owner Approval)
- **Model:** Existing `z-image-turbo-q4` (`mflux-train --config ... --low-ram --mlx-cache-limit-gb 8 --vae-tiling`)
- **Dataset:** `4–6` synthetic fictional character images (generated locally, zero private likenesses)
- **Resolution:** `512×512` · **Batch size:** `1` · **LoRA rank:** `4` · **Steps:** `15–20` (1 epoch smoke test)
- **Expected runtime:** `~2–6 min` (estimate, not yet locally measured)
- **Stop conditions:** Abort immediately if memory free `< 10%`, swap grows `> 2 GB`, or disk free `< 30 GiB`.
- **Rollback:** Delete temporary training output dir; zero impact on existing models or user DB.

## 3. Recommended Phased Implementation Order (`M18`)
1. **Priority A:** Multi-reference FLUX.2 Klein 4B (`--image-paths`) character-conditioned generation (zero training, zero downloads).
2. **Priority B:** Safe LoRA registry (`safetensors` import, SHA-256, `--lora` inference wiring).
3. **Priority C:** Dataset Studio & versioned character identity splits + `Qwen2.5-VL` assisted captioning.
4. **Priority D:** Minimal `mflux-train` smoke test (**requires explicit approval below**).
5. **Priority E:** Full character LoRA training (only after smoke test passes memory/swap/quality checks).
6. **Priority F:** Consistency Lab & unified AI Influencer campaign workflow.

## Approval Question for Phase 6.7B
Do you approve starting **Phase 6.7B Priorities A–C** (multi-ref FLUX.2, LoRA registry/inference, Dataset Studio — zero downloads, zero training), and separately approve **Priority D** (the 15–20 step `mflux-train` smoke test on `z-image-turbo-q4`)?
