# Phase 6.7B — Acceptance Report (Priorities A–D)

## Summary

Phase 6.7B implemented and verified Priorities A–C end-to-end on Apple M4 Pro (24 GB unified memory, macOS arm64) and executed the authorized minimal Priority D `mflux-train` smoke test offline. Priority D was **honestly stopped without downloading unapproved weights** when `mflux-train` (`mflux 0.25.0`) attempted two unapproved Hugging Face downloads.

| Priority | Scope | Status | Real Evidence |
|---|---|---|---|
| **A** | Multi-reference FLUX.2 Klein 4B (`--image-paths`) | **VERIFIED_REAL** | `docs/phase6/evidence/phase67b_multiref.json` (`prompt_only` 9.78s, `single_ref` 14.73s, `multi_ref_2` 20.50s, `HF_HUB_OFFLINE=1`) |
| **B** | Local LoRA Registry (safetensors-only, SHA-256, dependency-safe `409 ADAPTER_IN_USE`, restrictive default, `--lora-paths`/`--lora-scales`) | **VERIFIED_AUTOMATED** | `backend/tests/test_phase67b_lora_dataset.py` (real inference test deferred until an approved LoRA adapter is trained or supplied) |
| **C** | Native Dataset Studio (SQLite v8, splits, duplicate SHA-256 rejection, real `Qwen2.5-VL` captioning) | **VERIFIED_REAL** | `docs/phase6/evidence/phase67b_dataset.json` (`items=4`, `dup_rejected=True`, `vlm_caption=7.36s`) |
| **D** | Minimal `mflux-train` smoke test (`z-image-turbo-q4`, 512px, rank 4, 16 steps) | **BLOCKED_BY_UNAPPROVED_DOWNLOAD** | `docs/phase6/evidence/phase67b_smoke_train.json` (`rc=1`, `OfflineModeIsEnabled`) |

## Build & Regression Baseline

- **Backend pytest:** `67 passed, 1 skipped, 1 warning in 17.46s` (includes 3 new Phase 6.7B tests in `backend/tests/test_phase67b_lora_dataset.py`).
- **Swift tests:** `5 passed, 0 failed`.
- **Release macOS bundle:** `dist/Local AI Creator Studio.app` (`RELEASE_OK`, signed locally).
- **New native UI:** `desktop/Sources/CreatorStudioApp/Features/DatasetTrainingStudioView.swift` integrated under sidebar `Datasets & LoRA`. Pause/resume training is explicitly not advertised as supported.

## Required Owner Decision Before Priority D Retry / Longer Training

Running `mflux-train` for `z-image-turbo` strictly offline failed because `mflux 0.25.0`:
1. Rejects a local snapshot path inside JSON `model` with `ValueError: Flux1 training is no longer supported.` (`mflux/models/common/training/runner.py:148`).
2. When `model: "z-image-turbo"` is set, attempts to download `Tongyi-MAI/Z-Image-Turbo` (rev `f332072aa78be7aecdf3ee76d5c247082da564a6`) instead of reusing `mflux-community/z-image-turbo-mflux-q4`.
3. Unconditionally loads `ostris/zimage_turbo_training_adapter:zimage_turbo_training_adapter_v2.safetensors` (`runner.py:42,163`), which is **not cached locally**.

No external downloads were performed. No fabricated adapter weights were produced.
