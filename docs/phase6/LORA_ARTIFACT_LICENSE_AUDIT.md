# Phase 6.7C.1 — Artifact License & Storage Audit (Metadata Only — Zero Downloads)

## 1. `ostris/zimage_turbo_training_adapter`
- **Immutable revision:** `654cd1bf8b3589d9442cb1c5e35221879e1af4f3`
- **Required file:** `zimage_turbo_training_adapter_v2.safetensors`
- **Exact size:** `340,194,488 bytes` (`0.317 GiB` / `324.4 MiB`)
- **LFS SHA-256:** `20a541d3e016ab8de0da076321b48b6cd9b3ffd072d9df830a068220ab2265f6`
- **License (HF cardData):** **`apache-2.0`**
- **Base model:** `Tongyi-MAI/Z-Image-Turbo`
- **Saved-LoRA separation:** Confirmed at `z_image_training_adapter.py:111` (`# Only save the trainable LoRA (exclude assistant/training adapters)`). The assistant LoRA is NOT merged into the exported trained LoRA.

## 2. `Tongyi-MAI/Z-Image-Turbo`
- **Pinned revision:** `f332072aa78be7aecdf3ee76d5c247082da564a6`
- **License (HF cardData):** **`apache-2.0`**
- **Total repo size:** **`30.640 GiB`**
- **Required model files (excluding `assets/` ~50 MB):**
  - `transformer/`: `9.289 + 9.289 + 4.351 = 22.929 GiB`
  - `text_encoder/`: `3.686 + 3.714 + 0.093 = 7.493 GiB`
  - `vae/diffusion_pytorch_model.safetensors`: `0.156 GiB`
  - `tokenizer/` + configs: `~0.015 GiB`
  - **Subtotal:** **`~30.59 GiB`**

## 3. Storage Budget (Minimum 30 GiB Free Disk Reserve)

Current available disk: **`61.00 GiB / 460 GiB`**.

| Option | Download (GiB) | Temp Overhead (est.) | Remaining Free Disk | Meets 30 GiB Reserve? |
|---|---:|---:|---:|---|
| **Option A — `flux2-klein-4b-q4` via `model_path` (zero download)** | **0.000** | ~0.2 GiB (checkpoints) | **~60.8 GiB** | **YES** |
| **Option B — `z-image-turbo-q4` via `model_path` + assistant LoRA only** | **0.317** | ~0.5 GiB | **~60.2 GiB** | **YES** |
| **Option C — Upstream `Tongyi-MAI/Z-Image-Turbo` + assistant LoRA** | **30.907** | 1–3 GiB | **~27–30 GiB** | **NO (too tight)** |

**Recommendation:** Do **NOT** download the `30.59 GiB` upstream `Tongyi-MAI/Z-Image-Turbo` repo on this machine while free disk is `61 GiB`. Prioritize **Option A (zero-download FLUX.2 `model_path` smoke test)** or **Option B (`324.4 MiB` assistant adapter + existing Z-Image `model_path`)**.
