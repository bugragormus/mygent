# Handoff — MyGent (Local AI Creator Studio)

**Updated:** 2026-12-25  
**Phase Status:** **Phase 6.4B COMPLETE (10 verified local models; Option B Z-Image Q6 deferred)** — stopping after Phase 6.4B.  
**Branch / Remote:** `main` → `https://github.com/bugragormus/mygent.git`

## Phase 6.4B Verified Integrations
- **`qwen3-8b-4bit`** (`mlx-community/Qwen3-8B-4bit`, `545dc4251c`, `4.306 GiB`, `Apache-2.0`, `allowed`): offline TR `5.57s`, EN `4.94s`, JSON `4.75s`. `qwen3-4b-4bit` retained as lightweight default.
- **`chatr-omni-2.1-mlx-4bit`** (`VisualInference/ChatR-Omni-Image-2.1-Uncensored-MLX-4bit`, `2f02ad877d`, `9.909 GiB`, `qwen-research`, **`restricted`**): routed to `mflux-generate-qwen-2.1` / `-edit`; real offline T2I smoke test **`26.31s`** (`250,369 B`, `512×512`, `8 steps`); commercial export **blocked with HTTP `403`**.
- **Free disk:** **`47 GiB / 460 GiB`** (`+17 GiB` above `30 GiB` reserve).
- **Tests:** Backend **`74 passed, 1 skipped, 1 warning in 17.44s`** · Swift **`5 passed, 0 failed`** · Release app `RELEASE_OK`.
