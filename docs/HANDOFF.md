# Handoff — MyGent (Local AI Creator Studio)

**Updated:** 2026-12-25  
**Phase Status:** **Phase 6.7A (LoRA & Advanced Character Engine Research & Feasibility) COMPLETE** — awaiting explicit owner approval before Phase 6.7B.  
**Owner Audio Acceptance:** Audio Studio UI & listening samples recorded as **`USER-VERIFIED`**. Phase 6.9 verification backlog explicitly preserved (`docs/phase6/CHARACTER_REMAINING_ISSUES.md`).  
**Branch / Remote:** `main` → `https://github.com/bugragormus/mygent.git`

## Key Phase 6.7A Findings
- **Zero new downloads required:** Both already-installed Apache-2.0 models (`z-image-turbo-q4` & `flux2-klein-4b-q4`) have native LoRA loading **and** `mflux-train` training adapters installed in **`mflux 0.25.0`** (`z_image_training_adapter.py`, `flux2_base_training_adapter.py`, `flux2_edit_training_adapter.py`).
- **Multi-reference ready:** `mflux-generate-flux2-edit` natively exposes `--image-paths` (multiple references) + `--lora` / `--bake-lora`.
- **Disk:** **`68 Gi / 460 Gi`** free (`>= 30 GiB` reserve recommended during training checkpoints).

## Approval Package (`docs/phase6/LORA_DOWNLOAD_AND_TRAINING_APPROVAL.md`)
- **Priorities A–C** (multi-ref FLUX.2 API, safe LoRA registry/inference, Dataset Studio): **zero downloads, zero training**.
- **Priority D** (minimal smoke test): `z-image-turbo-q4`, `4–6` synthetic images, `512px`, `rank 4`, `batch 1`, `15–20` steps (`~2–6 min` est., `--low-ram --mlx-cache-limit-gb 8 --vae-tiling`).
