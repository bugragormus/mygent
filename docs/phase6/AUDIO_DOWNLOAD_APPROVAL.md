# Phase 6.6A — Audio Download Approval Package (`M9`)

**No audio weights or new runtime packages have been downloaded or installed.**  
**Current free disk:** `72 Gi / 460 Gi` (`>= 25 GiB` reserve policy).

| Candidate | Repository & Full Pinned SHA | Required Files (Exact) | Exact Size / SHA-256 | License | Free Disk After |
|---|---|---|---|---|---|
| **A (Recommended — EN fast)** | `mlx-community/Kokoro-82M-bf16` @ `a71e4d38b236d968966a2002c4c895dbd12b1c3c` | `kokoro-v1_0.safetensors` (+ config/voices) | **`0.305 GiB`** (`327,115,152 B`) · `4e9ecdf03b8b6cf9...` | **Apache-2.0 (`allowed`)** | `~71.7 Gi` |
| **B (Recommended — TR+EN + Cloning)** | `ResembleAI/chatterbox` @ `5bb1f6ee58e50c3b8d408bc82a6d3740c2db6e18` | `t3_mtl23ls_v3.safetensors` + `s3gen_v3.safetensors` (+ small config/tok) | **`~2.98 GiB`** (`2,143,989,928` + `1,056,381,804 B`) · `5abca832...` / `4a46190f...` | **MIT (`allowed`)** | **`~68.7 Gi`** |
| Optional / Deferred | `Qwen3-TTS-0.6B-Base-bf16` (`1.71 GiB`), `Dia-1.6B` (`6.00 GiB`), `KittenTTS` (`0.02 GiB`) | — | — | Apache-2.0 | Deferred |

- **Runtime Setup (on approval):** Isolated `audio-env/` via `uv` with pinned `mlx-audio` (no edits to existing `mflux` / `backend/.venv`!).
- **First Inference Tests:** 1 short EN ad sentence (Kokoro) + 1 short TR ad sentence with `ç, ğ, ı, ö, ş, ü` (Chatterbox).
- **Rollback Plan:** Delete `audio-env/` and `~/.cache/mygent/models/{kokoro-82m,chatterbox-mtl}/`; zero impact on existing pipelines.

## Approval Question
Do you approve installing isolated **`audio-env/` (`mlx-audio`)** and downloading **Candidate A (`Kokoro-82M`, `0.305 GiB`)** and **Candidate B (`Chatterbox Multilingual v3`, `~2.98 GiB`)** for **Phase 6.6B**?
