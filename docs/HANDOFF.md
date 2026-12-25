# Handoff — MyGent (Local AI Creator Studio)

**Updated:** 2026-12-25  
**Phase Status:** **Phase 6.7B complete for Priorities A–C; Priority D honestly stopped at unapproved external download gate** — awaiting owner approval before downloading `ostris/zimage_turbo_training_adapter` / upstream `Tongyi-MAI/Z-Image-Turbo` or running longer training.  
**Owner Audio Acceptance:** Audio Studio UI & listening samples recorded as **`USER-VERIFIED`**. Phase 6.9 verification backlog explicitly preserved (`docs/phase6/CHARACTER_REMAINING_ISSUES.md`).  
**Branch / Remote:** `main` → `https://github.com/bugragormus/mygent.git`

## Phase 6.7B Verified Deliverables
- **Priority A (Multi-ref FLUX.2 Klein 4B — `VERIFIED_REAL`):** `MfluxAdapter`, `GenerationRequest`, and `JobScheduler` wired with `reference_asset_ids` → `--image-paths` + provenance & restrictive license inheritance. Real offline comparison (`docs/phase6/evidence/phase67b_multiref.json`): `prompt_only` `9.78s` (`3358.7 MB`), `single_ref` `14.73s` (`3471.4 MB`), `multi_ref_2` `20.50s` (`3594.2 MB`), 3 distinct SHA-256 outputs.
- **Priority B (LoRA Registry — `VERIFIED_AUTOMATED`):** SQLite v8 `lora_adapters`, `LoraDatasetStore`, `/loras/*` REST API, `.safetensors`-only validation, SHA-256, restrictive `commercial_allowed=False` default, dependency-safe `409 ADAPTER_IN_USE` delete, `--lora-paths`/`--lora-scales` forwarding (`backend/tests/test_phase67b_lora_dataset.py`).
- **Priority C (Dataset Studio — `VERIFIED_REAL`):** SQLite v8 `character_datasets`/`character_dataset_items`, `/datasets/*` REST API, `train`/`validation`/`held_out_eval` splits, duplicate SHA-256 rejection, real `Qwen2.5-VL` captioning (`docs/phase6/evidence/phase67b_dataset.json`: `items=4`, `dup_rejected=True`, `vlm_caption=7.36s`).
- **Native UI:** `desktop/Sources/CreatorStudioApp/Features/DatasetTrainingStudioView.swift` integrated under sidebar `Datasets & LoRA`. Pause/resume training is not advertised as supported.
- **Priority D (`mflux-train` smoke test — `BLOCKED_BY_UNAPPROVED_DOWNLOAD`):** Dry-run validated (`✅ Training config validated.`), but offline execution revealed `mflux 0.25.0` (a) rejects a local snapshot path in JSON `model` with `ValueError: Flux1 training is no longer supported.`, (b) tries to download `Tongyi-MAI/Z-Image-Turbo` (`f332072aa78be7aecdf3ee76d5c247082da564a6`), and (c) unconditionally requires uncached `ostris/zimage_turbo_training_adapter:zimage_turbo_training_adapter_v2.safetensors`. Zero unapproved downloads performed (`docs/phase6/evidence/phase67b_smoke_train.json`).

## Tests & Build
- Backend pytest: **`67 passed, 1 skipped, 1 warning in 17.46s`**
- Swift tests: **`5 passed, 0 failed`**
- Release bundle: `dist/Local AI Creator Studio.app` (`RELEASE_OK`)
- Free disk: **`64.27 GiB`** (`>= 25 GiB` reserve preserved)
- Swap: `5639.19 MB / 6144.00 MB`

## Key Reports
- `docs/phase6/PHASE67B_ACCEPTANCE_REPORT.md`
- `docs/phase6/MULTI_REFERENCE_VERIFICATION.md`
- `docs/phase6/LORA_TRAINING_SMOKE_TEST.md`
