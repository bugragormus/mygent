# Handoff — MyGent (Local AI Creator Studio)

**Updated:** 2026-12-25  
**Phase Status:** **Phase 6.7C.1 COMPLETE — awaiting explicit owner choice (A / B / E) before Phase 6.7C.2.**  
**Branch / Remote:** `main` → `https://github.com/bugragormus/mygent.git`

## Phase 6.7C.1 Key Deliverables
- **Root cause (`docs/phase6/LORA_TRAINING_ROOT_CAUSE.md`):** Found official `model_path` key (`training_spec.py:464`) separate from `model`; confirmed `mflux-train` disables prequantized resolution (`cli/train.py:9-11`) and `ZImageTrainingAdapter` unconditionally requires uncached `ostris/zimage_turbo_training_adapter:zimage_turbo_training_adapter_v2.safetensors` (`340,194,488 B`, Apache-2.0, SHA-256 `20a541d3e016ab8de0da076321b48b6cd9b3ffd072d9df830a068220ab2265f6`), while `Flux2TrainingAdapter` requires **no** assistant LoRA.
- **Storage audit (`docs/phase6/LORA_ARTIFACT_LICENSE_AUDIT.md`):** Full upstream `Tongyi-MAI/Z-Image-Turbo` is **`30.640 GiB`**, which does **not** safely fit within `61 GiB` free disk while maintaining the `30 GiB` reserve.
- **Security hardening:** Zero-dependency `safetensors_validator.py` rejects arbitrary bytes, bad headers, truncation, overlapping offsets, unsupported dtypes, unpaired/mixed-rank LoRA tensors, incompatible architectures, full weights, symlinks, and post-registration tampering (`verify_lora_integrity()`).
- **Dataset immutable versioning:** SQLite v9 `character_dataset_versions`, real PNG/JPEG header dimensions, cross-split duplicate rejection, `train`-only export manifest.
- **Live Readiness UI:** `GET /training/readiness` wired into `DatasetTrainingStudioView.swift` (`pause_resume_supported=False`).

## Tests & Hardware Baseline
- **Backend pytest:** `69 passed, 1 skipped, 1 warning in 19.57s`
- **Swift tests:** `5 passed, 0 failed`
- **Disk / Swap:** `61 GiB` free / `5519.19 MB` swap used (0 active heavy processes)
- **Next action:** Owner chooses Option **A** (zero-download FLUX.2 `model_path` smoke test), **B** (`324.4 MiB` assistant LoRA for Z-Image `model_path`), or **E** (defer training).
