# Phase 6.7A — Character Consistency & LoRA Research (`M3–M5`)

**Date:** 2026-12-25 · **No weights downloaded; no training executed.**

## Three Approaches Evaluated
### Approach A — Reference-Conditioned Generation (No Training) — **Priority A**
- `mflux-generate-flux2-edit` natively supports **`--image-paths`** (multiple reference images!), `--lora`, `--low-ram`, `--mlx-cache-limit-gb`, and `--vae-tiling`.
- Fits cleanly in 24 GB unified memory using the **already installed** `flux2-klein-4b-q4` (`4.30 GB`, Apache-2.0). Zero new downloads required.

### Approach B — LoRA Adapter Inference — **Priority B**
- Both `z_image` (`z_image_lora_mapping.py`) and `flux2` support safetensors LoRA loading via `--lora PATH [SCALE]`, `--lora-paths`, `--lora-scales`, and `--bake-lora` / `--no-bake-lora`.
- `mflux-lora-library list` discovers local `.safetensors` adapters via `LORA_LIBRARY_PATH`.
- External adapters must be treated as untrusted files (safetensors only, SHA-256 verified, unknown license defaults to non-commercial).

### Approach C — Local LoRA Training (`mflux-train`) — **Priority D/E**
- **Locally verified in installed `mflux 0.25.0`:**
  - `mflux-train --config CONFIG` / `--resume RESUME` / `--dry-run` / `--quantize` / `--low-ram` / `--mlx-cache-limit-gb` / `--vae-tiling`
  - Installed training adapters: **`z_image_training_adapter.py`** (repo's own default `train.json` uses `"model": "z-image-turbo"`!), **`flux2_base_training_adapter.py`**, and **`flux2_edit_training_adapter.py`**.
- **24 GB Unified Memory Budget (Conservative Estimate, NOT Locally Measured):**
  - Base weights (Q4/Q8): `~5–8 GB` · LoRA rank `4–8` + AdamW optimizer + gradients: `~1.5–3.5 GB` · Latents/activations (`512px`, `batch_size=1`, `--low-ram`): `~4–6 GB` · macOS reserve: `~4–6 GB` → **`~15–20 GB` estimated peak** (tight; swap monitoring mandatory).
- **Duration Estimate Ranges (NOT Locally Measured):**
  - Smoke test (10–20 steps, 512px, rank 4): `~2–6 min`
  - 100 steps: `~10–25 min` · 250 steps: `~25–60 min` · 500–1000 steps: `~1–3.5 hrs`
