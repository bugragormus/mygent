# SeedVR2 3B Enhancement Integration (`M3`)

**Date:** 2026-12-25  
**Repository:** `numz/SeedVR2_comfyUI` (configured verbatim in installed `mflux 0.25.0`)  
**Pinned Revision:** `09ced71023636e9bc8cdf9cdecfb2625d1e691e8`  
**License:** `Apache-2.0` (`commercial_status: allowed`)  
**Runtime:** `mflux-upscale-seedvr2` (`mflux 0.25.0`, arm64)

## Verified Artifacts (SHA-256 Confirmed, Outside Git)
- `seedvr2_ema_3b_fp16.safetensors` (`6.317 GiB`, `6783018808` bytes) — `sha256=2fd0e03a3dad24e07086750360727ca437de4ecd456f769856e960ae93e2b304`
- `ema_vae_fp16.safetensors` (`0.467 GiB`, `501324814` bytes) — `sha256=20678548f420d98d26f11442d3528f8b8c94e57ee046ef93dbb7633da8612ca1`

## Architecture & Guarantees
- Implemented in `backend/src/studio/adapters/seedvr2.py` with zero-dependency stdlib PNG dimension parsing (`read_png_dimensions`).
- Safe resolution admission bounds: `[256, 2160]`; softness `[0.0, 1.0]`.
- Uses `--quantize 4`, `--low-ram`, `--vae-tiling`, `--mlx-cache-limit-gb 8`, `--no-exif`.
- Executes exclusively under `Scheduler.acquire_heavy_slot(cancel_event, owner=...)`.
- Every enhanced asset is persisted as a **new** SQLite asset linked via `parent_ids=[src.id]`, inherits `commercial_status`, and sets `approved=False` so prior human approvals never auto-approve materially modified images.

## Real Inference Evidence
- Unified workflow run (`d2a4c282`, node `n6`): **`512×512 → 1024×1024` in `9,104 ms`**, registered as asset `9880c812` linked to parent `27046825`.
