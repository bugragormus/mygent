# PhotoAgent-UGC-Reward-7B-GGUF Integration (`M2`)

**Date:** 2026-12-25  
**Repository:** `prithivMLmods/PhotoAgent-UGC-Reward-7B-GGUF`  
**Pinned Revision:** `d62a7a64fd3b50e3f21c05d04d3bb9f68db44180`  
**License:** `MIT` (`commercial_status: allowed`)  
**Runtime:** `llama-mtmd-cli` (`version 1.1.1 build 12977`, arm64)

## Verified Artifacts (SHA-256 Confirmed, Outside Git)
- `PhotoAgent-UGC-Reward-7B.Q4_K_M.gguf` (`4.361 GiB`, `4683079360` bytes) — `sha256=f20d881bbbd395458072f3f5b51f80e4376ba2e998038c91f1f246c052cac503`
- `PhotoAgent-UGC-Reward-7B.mmproj-q8_0.gguf` (`0.797 GiB`, `856130944` bytes) — `sha256=22d1b418ca83758e2171aeff60931f050276313ecdee550a18672f0c24f59129`

## Architecture & Guarantees
- Implemented in `backend/src/studio/adapters/photoagent.py`.
- Executes locally via `llama-mtmd-cli` under `Scheduler.acquire_heavy_slot(cancel_event, owner=...)`.
- Strict `<answer>[1-5]</answer>` parser (`parse_photoagent_rating`); rejects malformed and out-of-range outputs (`0`, `6`, prose).
- Optional linear transform `(rating - 1) / 4` is explicitly labeled as a mathematical transform, **not** a calibrated probability or confidence score.
- Complements `Qwen2.5-VL-7B-Instruct-4bit` (general visual reviewer) without replacing it.

## Real Inference Evidence
- Standalone synthetic gradient PNG smoke test: `<answer>2</answer>` (`rating: 2/5`, `0.25`, `9154 ms`).
- Real Z-Image ceramic mug photo (run `5e41d964`): `rating: 3/5 (ok_answer_tag, 4142 ms)`.
- Unified workflow run (`d2a4c282`, asset `27046825`): `rating: 3/5 (ok_answer_tag, 4255 ms)`.
