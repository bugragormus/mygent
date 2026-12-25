# Phase 6.7D — Character Training Resource Audit

## Root Cause of Phase 6.7C.2 Disk Drop (~6.03 GiB)
- Entire `outputs/phase67c/f_out_20261225_130303/` directory totaled only **`6.3 MB`**:
  - `0000016_checkpoint.zip`: `2.6 MB` (`0000016_adapter.safetensors`: `964 KB`, `0000016_optimizer.safetensors`: `1.9 MB`)
  - `0000000_checkpoint.zip`: `448 KB`
  - `preview/`: `348 KB` · `loss/`: `28 KB`
- **Actual cause of ~6.03 GiB disk reduction:** macOS encrypted swapfiles (`/System/Volumes/VM/swapfile6, 8, 9` created at `13:03`). Once the training process exited, macOS reclaimed most of that space (free disk recovered `54.66 → 59 GiB`).

## Phase 6.7D Controlled 96-Step Run — Hardware Safety Stop
- **Baseline:** Disk `58.58 GiB` free · Swap `7534.50 MB` used · `0` active heavy processes · Guardrail ceiling `11630.50 MB` (`+4096.0 MB`).
- **Outcome:** Stopped cleanly by **`SIGTERM` (`rc=-15`)** after **`95.31s`**, **step `11/96`**, when swap delta reached **`+4432.38 MB`** (`peak 11966.88 MB`).
- **Disk floor during run:** **`55.53 GiB`** (`+25.53 GiB` above the `30 GiB` reserve).
- **Orphan check:** **`ZERO_ORPHANS`** (`ps aux` confirmed no lingering `mflux-train` process).
- **Checkpoints written:** `0` (stopped before the first checkpoint boundary at step `24`).
- **Key observation:** On **24 GB unified memory**, `flux2-klein-4b-q4` LoRA training with `--low-ram --mlx-cache-limit-gb 8 --vae-tiling` drives `+4.4–5.8 GiB` of swap growth even within the first `11–16` steps. Longer local runs (`> 16 steps`) require either a **higher explicitly approved swap ceiling**, **smaller target scope**, or **off-device / future hardware** rather than pushing past safety guardrails.
