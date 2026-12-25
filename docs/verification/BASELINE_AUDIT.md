# Phase 5.1 — Baseline Audit (V0)

**Date:** 2026-12-25  
**Starting Commit (V0 baseline):** `77bae7567b3494b23dee0f1ed66f269c836b57da`  
**V1 Fix Checkpoint:** `f0fb064` (`main`, pushed to `origin/main`)  
**Target Hardware:** Apple M4 Pro, 24 GB unified memory, macOS 27.2.1 (`arm64`)  
**Phase Gate:** Phase 6 suspended pending Phase 5.1 completion.

## Baseline Test Suite Results (at `77bae75`)
- **Backend pytest (`cd backend && uv run pytest -v`):** `39 passed, 1 skipped, 1 warning in 4.55s`
- **Swift tests (`cd desktop && swift test`):** `5 passed, 0 failed in 0.010s`
- **Release package:** `dist/Local AI Creator Studio.app` (ad-hoc signed)

## Active Installed Models (Apache-2.0, verified locally)
| Model ID | Repository | Size | Pinned Revision | Commercial Status |
|---|---|---|---|---|
| `z-image-turbo-q4` | `mflux-community/z-image-turbo-mflux-q4` | 5.50 GB | `f427e257d8e6ffa03edd4d9ac554a05809da456c` | `allowed` |
| `flux2-klein-4b-q4` | `mflux-community/flux2-klein-4b-mflux-q4` | 4.30 GB | `794cd159538149ad9830848508c31f0ea7088e58` | `allowed` |
| `qwen3-4b-4bit` | `mlx-community/Qwen3-4B-4bit` | 2.12 GB | `4dcb3d101c2a062e5c1d4bb173588c54ea6c4d25` | `allowed` |
| `qwen25-vl-7b-4bit` | `mlx-community/Qwen2.5-VL-7B-Instruct-4bit` | 5.27 GB | `fdcc572e8b05ba9daeaf71be8c9e4267c826ff9b` | `allowed` |

Optional large models (`ChatR Omni 4-bit`, `PhotoAgent UGC 7B GGUF`, `SeedVR2 3B`, `Z-Image Turbo Q6`) remain **DEFERRED** and were not downloaded.

## Initial Gaps Identified at V0
1. **`tpl-quality-retry` output payload mismatch:** Node `n4` (`conditional`) forwarded the upstream `review` dictionary on `true` instead of the `image` `asset_id`, causing `n6` (`asset_output`) to print `Output asset {'id': '` instead of a typed asset UUID.
2. **Native JSON Import & Paste controls in `VisualWorkflowStudioView.swift`:** Required `NSOpenPanel` JSON import and clipboard paste actions in the Inspector.
3. **Outdated `KNOWN_ISSUES.md` item #1:** `GET /projects/{id}/assignments` was already implemented in Phase 4.1 (`67b387c`) and verified in Phase 5.1.
4. **Screen Recording TCC permission:** `screencapture -x` remains blocked in the non-interactive shell environment (`could not create image from display`).
5. **60-minute sustained benchmark:** Prior soak test was 30 minutes (`scripts/phase3_soak_30m.py`); Phase 5.1 requires a minimum 60-minute run (`scripts/phase51_soak_60m.py`).
