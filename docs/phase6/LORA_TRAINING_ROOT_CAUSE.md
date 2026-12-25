# Phase 6.7C.1 — MFLUX 0.25.0 LoRA Training Root Cause Analysis

## Failure A: `ValueError: Flux1 training is no longer supported.`
- **Source:** `mflux/models/common/training/runner.py:148`
- **Root cause:** In Phase 6.7B we placed a local filesystem snapshot path in the JSON `model` field. `TrainingRunner.train()` matches `ModelConfig.from_name(training_spec.model).model_name` against known built-in model IDs; any unrecognized string falls through the `if/elif` chain to the `else:` branch raising `Flux1 training is no longer supported`.
- **Official supported fix (no site-packages edit):** `TrainingSpec` (`mflux/models/common/training/state/training_spec.py:464`) officially accepts a **separate `model_path` key** (`model_path=config.get("model_path")`) while keeping `model` as `"z-image-turbo"` or `"flux2-klein-4b"`. Verified with `--dry-run` (`✅ Training config validated.`).

## Failure B: Attempted download of `Tongyi-MAI/Z-Image-Turbo`
- **Source:** `mflux/models/common/cli/train.py:9-11`
  ```python
  # Training keeps the upstream weights in this release (#938)
  with PrequantizedResolution.disabled():
      _main()
  ```
- **Root cause:** `mflux-train` intentionally disables prequantized repo resolution (`mflux-community/z-image-turbo-mflux-q4`). Without `model_path`, it attempts to download the full **`30.640 GiB`** upstream `Tongyi-MAI/Z-Image-Turbo` repo (`f332072aa78be7aecdf3ee76d5c247082da564a6`).

## Failure C: Uncached `ostris/zimage_turbo_training_adapter`
- **Source:** `mflux/models/common/training/runner.py:42,163`
  ```python
  ZIMAGE_TURBO_TRAINING_ADAPTER = "ostris/zimage_turbo_training_adapter:zimage_turbo_training_adapter_v2.safetensors"
  ```
- **Root cause:** `ZImageTrainingAdapter` unconditionally loads this assistant LoRA during training (and excludes it from saved LoRA outputs per `z_image_training_adapter.py:111`). It is **not cached locally**.
- **Contrast with FLUX.2:** `Flux2TrainingAdapter` (`mflux/models/flux2/training_adapter/flux2_training_adapter.py`) does **not** load any assistant training adapter in `TrainingRunner.train()`.
