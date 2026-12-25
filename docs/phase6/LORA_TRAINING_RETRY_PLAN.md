# Phase 6.7C.1 — Minimal Training Retry Plan (Ready for Phase 6.7C.2 Approval)

> Do NOT execute until explicit owner authorization is granted.

## Option A — Zero-Download Smoke Test (`flux2-klein-4b-q4` via `model_path`)
- **Config:** `outputs/phase67c/f_retry_model_path.json` (dry-run validated: `✅ Training config validated.`)
- **Command:**
  ```bash
  HF_HUB_OFFLINE=1 mflux-train \
    --config outputs/phase67c/f_retry_model_path.json \
    --low-ram --mlx-cache-limit-gb 8 --vae-tiling
  ```
- **Downloads required:** **0 bytes**
- **Safety:** Exclusive scheduler lock, `>= 30 GiB` free disk reserve, stop if swap exceeds `14 GiB`, critical memory pressure, thermal throttle, or timeout (`600s`).
- **Caveat:** If `flux2-klein-4b-mflux-q4` prequantized weights prove incompatible with runtime `quantize: 4` training in `Flux2Klein`, fail cleanly without modifying site-packages and fall back to Option B or Defer.

## Option B — Z-Image-Turbo `model_path` + Assistant Adapter (`324.4 MiB`)
- **Required download:** `ostris/zimage_turbo_training_adapter` @ `654cd1bf8b3589d9442cb1c5e35221879e1af4f3` → `zimage_turbo_training_adapter_v2.safetensors` (`340,194,488 B`, SHA-256 `20a541d3e016ab8de0da076321b48b6cd9b3ffd072d9df830a068220ab2265f6`, `Apache-2.0`).
- **Config:** `outputs/phase67c/z_retry_model_path.json` (dry-run validated: `✅ Training config validated.`)
- **Command:**
  ```bash
  HF_HUB_OFFLINE=1 mflux-train \
    --config outputs/phase67c/z_retry_model_path.json \
    --low-ram --mlx-cache-limit-gb 8 --vae-tiling
  ```
- **Disk impact:** `~0.32 GiB` download → **`~60.2 GiB` free** (safely above `30 GiB` reserve).
