# Phase 6.7C.1 — Acceptance Report & Owner Approval Package

## Summary

Phase 6.7C.1 completed the MFLUX 0.25.0 training root-cause audit, metadata-only artifact/license/storage audit, genuine safetensors + LoRA security hardening, immutable dataset versioning, live training readiness UI, and exact Phase 6.7C.2 retry plan — with **zero unapproved downloads** and **zero runtime edits**.

| Area | Status | Evidence |
|---|---|---|
| M0–M1 Root-cause audit | **VERIFIED_REAL** | `docs/phase6/LORA_TRAINING_ROOT_CAUSE.md` (`model_path` found; `PrequantizedResolution.disabled()`; `ostris` assistant adapter) |
| M2–M3 Artifact, license & storage audit | **VERIFIED_REAL** | `docs/phase6/LORA_ARTIFACT_LICENSE_AUDIT.md` (metadata-only HF API, exact SHA-256 & byte sizes) |
| M4 Hardware admission | **VERIFIED_REAL** | `61 GiB` free disk, `5519.19 MB` swap baseline, `33,671` free pages, 0 active heavy processes |
| M5–M7 Safetensors & LoRA hardening | **VERIFIED_AUTOMATED** | `backend/src/studio/storage/safetensors_validator.py`, `backend/tests/test_phase67c_security_and_versioning.py` (rejects fake bytes, bad headers, truncation, overlap, unsupported dtype, unpaired/mixed-rank LoRA, incompatible arch, full weights, symlinks, post-reg tampering) |
| M8 Immutable dataset versioning | **VERIFIED_AUTOMATED** | SQLite v9 `character_dataset_versions`, real PNG/JPEG header dims, cross-split dup rejection, `train`-only export manifest |
| M12 Live Training Readiness UI | **VERIFIED_AUTOMATED** | `GET /training/readiness` + `DatasetTrainingStudioView.swift` displaying real blockers and `pause_resume_supported=False` |
| M14 Retry Plan | **VERIFIED_REAL (dry-run)** | Both `outputs/phase67c/f_retry_model_path.json` and `z_retry_model_path.json` passed `--dry-run` |
| Real LoRA training & inference | **PENDING (Phase 6.7C.2)** | Awaiting explicit owner authorization below |

## Regression & Build Verification
- **Backend pytest:** `69 passed, 1 skipped, 1 warning in 19.57s`
- **Swift tests:** `5 passed, 0 failed`
- **Release bundle:** `dist/Local AI Creator Studio.app` (building/verifying in final task)

## M20 — Owner Approval Choices for Phase 6.7C.2
Please select **one** option to proceed:

- **A (Recommended first — 0 bytes download):** Authorize one minimal zero-download smoke test of `flux2-klein-4b-q4` via `model_path` (`outputs/phase67c/f_retry_model_path.json`, 16 steps, 512px, rank 4, offline).
- **B (`324.4 MiB` download, Apache-2.0):** Approve downloading **only** `ostris/zimage_turbo_training_adapter:zimage_turbo_training_adapter_v2.safetensors` (`340,194,488 B`, SHA-256 `20a541d3e016ab8de0da076321b48b6cd9b3ffd072d9df830a068220ab2265f6`) and retry `z-image-turbo-q4` via `model_path`.
- **C (NOT recommended — `30.91 GiB` download):** Upstream `Tongyi-MAI/Z-Image-Turbo` (`f332072aa78be7aecdf3ee76d5c247082da564a6`) + assistant adapter leaves `< 30 GiB` reserve on the current `61 GiB` free disk.
- **E (Defer):** Keep local LoRA training deferred and continue with reference-conditioned FLUX.2 generation, safe imported LoRA inference, and Dataset Studio.
