# Phase 6.7C.2 — Real LoRA Training Smoke Test (Option A — Zero Downloads)

Evidence file: `docs/phase6/evidence/phase67c2_option_a_verified.json`

## Path Selected
- **Selected:** **Option A — `flux2-klein-4b-q4` via supported `model_path` (`0 bytes` downloaded)**
- **Option B (`ostris/zimage_turbo_training_adapter`):** **NOT downloaded** (fallback unnecessary because Option A succeeded).
- **Option C (`Tongyi-MAI/Z-Image-Turbo`):** **NOT authorized and NOT downloaded.**

## Configuration
- **Runtime:** `mflux-train` (`mflux 0.25.0`, `HF_HUB_OFFLINE=1`)
- **Base model:** `flux2-klein-4b-q4` (`794cd159538149ad9830848508c31f0ea7088e58`, local snapshot via `model_path`)
- **Dataset:** 4 synthetic fictional character images (`512×512`)
- **Settings:** `rank=4`, `batch_size=1`, `num_epochs=4` (`16 steps`), `AdamW lr=1e-4`, `transformer_blocks.{0..4}.attn.{to_q,to_k}`, `--low-ram --mlx-cache-limit-gb 8 --vae-tiling`

## Real Execution & Resource Measurements
- **Exit code:** `0` (`rc=0`)
- **Total wall time:** `115.32s` (`4/4` encode in `7.36s`, `16/16` training steps in `88.0s`, avg **`5.53s/it`**)
- **Disk before / after:** `60.69 GiB` → `54.66 GiB` (above `30 GiB` minimum reserve)
- **Swap before / after:** `5471.19 MB` → `11287.81 MB` (`+5816.62 MB` — note: swap grew significantly during training!)
- **Loss trajectory (all 16 finite):** step 1 `1.1311` · step 4 `0.6311` · step 9 `0.6036` (min) · step 16 `1.1206`; batch loss step 0 `0.9001` → step 16 `0.8959`.

## Trained Adapter Verification
- **Checkpoint:** `0000016_checkpoint.zip` → extracted `0000016_adapter.safetensors`
- **Byte size:** `985,567 bytes` (`~0.94 MiB`)
- **SHA-256:** `9736c847118320c76cd0896b4a41ea873ec2ba39b069ce4160e93667d0262a2b`
- **Hardened validator:** `architecture_validated` (`20 tensors`, `10 lora_A/lora_B pairs`, `rank 4`, `F32`, `mflux_version=0.25.0`, `model=flux2-klein-4b`)
- **Registry persistence:** Reopened SQLite DB confirmed record + SHA-256 integrity (`OK`).

> **Scope note:** This 16-step run proves end-to-end technical feasibility of local Apple Silicon LoRA training and inference. It is **not** a production-quality character identity LoRA.
