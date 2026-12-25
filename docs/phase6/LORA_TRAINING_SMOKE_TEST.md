# Phase 6.7B — Priority D: Authorized Minimal LoRA Training Smoke Test

Evidence file: `docs/phase6/evidence/phase67b_smoke_train.json`

## Pre-Flight & Dry Run
- **Dry-run:** `HF_HUB_OFFLINE=1 mflux-train --config outputs/phase67b/train_smoke.json --low-ram --mlx-cache-limit-gb 8 --vae-tiling --dry-run` → `✅ Training config validated.`
- **Disk before / after:** `64.25 GiB` / `64.27 GiB` (well above `25 GiB` reserve)
- **Swap before / after:** `5639.19 MB` / `5639.19 MB`
- **Dataset:** 4 synthetic fictional character images (`512×512`) generated with `z-image-turbo-q4`.
- **Target flags:** `rank=4`, `batch_size=1`, `num_epochs=4` (`16 steps`), `--low-ram --mlx-cache-limit-gb 8 --vae-tiling`.

## Real Execution Outcome: BLOCKED (No Unapproved Downloads Performed)

Both offline execution attempts exited with `rc=1` in `5.01s`:

1. **Passing local snapshot path in JSON `model`:**
   ```text
   mflux/models/common/training/runner.py:148
   ValueError: Flux1 training is no longer supported.
   ```
2. **Passing `"model": "z-image-turbo"` with `HF_HUB_OFFLINE=1`:**
   ```text
   Downloading model from HuggingFace: Tongyi-MAI/Z-Image-Turbo...
   huggingface_hub.errors.OfflineModeIsEnabled: Cannot reach
   https://huggingface.co/api/models/Tongyi-MAI/Z-Image-Turbo/tree/f332072aa78be7aecdf3ee76d5c247082da564a6
   ```

Additionally, static inspection of installed `mflux 0.25.0` (`mflux/models/common/training/runner.py:42,163`) shows:
```python
ZIMAGE_TURBO_TRAINING_ADAPTER = "ostris/zimage_turbo_training_adapter:zimage_turbo_training_adapter_v2.safetensors"
```
This assistant training LoRA is **not cached locally** under `~/.cache/huggingface/hub/` and would be downloaded automatically during `mflux-train` for `z-image-turbo`.

## Next Step Requiring Explicit Owner Approval
To execute a real local LoRA training smoke test on this machine, approve downloading:
1. `ostris/zimage_turbo_training_adapter` (`zimage_turbo_training_adapter_v2.safetensors`) — required by `mflux 0.25.0` Z-Image-Turbo training runner.
2. Either `Tongyi-MAI/Z-Image-Turbo` (pinned rev `f332072aa78be7aecdf3ee76d5c247082da564a6`) **or** confirm testing an alternate local adapter flow after verifying disk budget (`64.25 GiB` currently free, `25 GiB` reserve required).
