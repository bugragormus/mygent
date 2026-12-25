# Phase 6.4B — Acceptance Report

## Approved Models Integrated (10 Verified Local Models Total)

| Model ID | Repository | Pinned Revision | Disk (GiB) | Runtime | License / Commercial | Status |
|---|---|---|---:|---|---|---|
| **`qwen3-8b-4bit`** | `mlx-community/Qwen3-8B-4bit` | `545dc4251c05440727734bcd94334791f6ab0192` | **4.306** | `mlx-lm` | `Apache-2.0` / **`allowed`** | **VERIFIED_REAL** (`qwen3-4b-4bit` kept as lightweight default) |
| **`chatr-omni-2.1-mlx-4bit`** | `VisualInference/ChatR-Omni-Image-2.1-Uncensored-MLX-4bit` | `2f02ad877d551717c1e203d62e386ccf58ea6c2e` | **9.909** | `mflux` (`mflux-generate-qwen-2.1` / `-edit`) | `qwen-research` / **`restricted`** | **VERIFIED_REAL (Experimental, Research-Only, `403` commercial export)** |

- **Option B (`z-image-turbo-q6`):** **DEFERRED** (not downloaded).
- **Free disk after both installs:** **`47 GiB / 460 GiB`** (`+17 GiB` above `30 GiB` reserve).

## Real Offline Inference Evidence (`HF_HUB_OFFLINE=1`)
- **`Qwen3-8B-4bit` vs `Qwen3-4B-4bit`** ([phase64b_qwen3_compare.json](file:///Users/bugragormus/Desktop/business/mygent/docs/phase6/evidence/phase64b_qwen3_compare.json)):
  - `tr_ad`: `5.57s` vs `3.91s` · `en_ad`: `4.94s` vs `3.31s` · `json_plan`: `4.75s` vs `3.27s`
  - Only `~1.6s` slower than 4B; keeping `qwen3-4b-4bit` as default lightweight planner and `qwen3-8b-4bit` as selectable quality upgrade.
  - Note: raw CLI `--max-tokens 160` hits Qwen3 `<think>` preamble before JSON unless thinking is stripped or given a larger token budget.
- **`ChatR-Omni-Image-2.1-Uncensored-MLX-4bit`** ([phase64b_chatr_smoke.json](file:///Users/bugragormus/Desktop/business/mygent/docs/phase6/evidence/phase64b_chatr_smoke.json)):
  - Ceramic coffee mug studio T2I (`512×512`, `8 steps`, seed `9401`): **`26.31s`**, `250,369 bytes`, SHA-256 `09f1ab779d77d382...`
  - License enforcement: `commercial_status="restricted"` — **commercial export blocked with HTTP `403` even when `approved=True`** (`test_phase64b_models.py`).
