# MyGent — Third-Party Notices & Model Licenses

Model weights are **not bundled** inside the MyGent `.dmg` installer; users download pinned revisions directly from upstream repositories under their respective licenses.

## Verified Local AI Models (10 Models)
| Model ID | Upstream Repository | License | Commercial Use | Redistribution Notes |
|---|---|---|---|---|
| `z-image-turbo-q4` | `mflux-community/z-image-turbo-mflux-q4` | Apache-2.0 | Allowed | Retain license & notice |
| `flux2-klein-4b-q4` | `mflux-community/flux2-klein-4b-mflux-q4` | Apache-2.0 | Allowed | Retain license & notice |
| `qwen3-4b-4bit` | `mlx-community/Qwen3-4B-4bit` | Apache-2.0 | Allowed | Retain license & notice |
| `qwen3-8b-4bit` | `mlx-community/Qwen3-8B-4bit` | Apache-2.0 | Allowed | Retain license & notice |
| `qwen2.5-vl-7b-4bit` | `mlx-community/Qwen2.5-VL-7B-Instruct-4bit` | Apache-2.0 | Allowed | Retain license & notice |
| `photoagent-ugc-reward-7b-gguf` | `prithivMLmods/PhotoAgent-UGC-Reward-7B-GGUF` | MIT | Allowed | Retain copyright notice |
| `seedvr2-3b` | `numz/SeedVR2_comfyUI` | Apache-2.0 | Allowed | Retain license & notice |
| `kokoro-82m-bf16` | `mlx-community/Kokoro-82M-bf16` | Apache-2.0 | Allowed | Retain license & notice |
| `chatterbox-mtl-v3` | `ResembleAI/chatterbox` | MIT | Allowed | Retain copyright notice |
| `chatr-omni-2.1-mlx-4bit` | `VisualInference/ChatR-Omni-Image-2.1-Uncensored-MLX-4bit` | **`qwen-research`** | **Non-commercial / Research-only** | **Commercial export blocked (HTTP 403)** |

## Core Runtime Dependencies
- **MLX / mlx-lm / mlx-vlm / mlx-audio** — MIT License (Apple & contributors)
- **mflux 0.25.0** — MIT License
- **llama.cpp (`llama-cli` / `llama-mtmd-cli`)** — MIT License
- **FFmpeg 9.1** — LGPL/GPL (verify exact build flags before bundling any binary)
- **FastAPI / Pydantic / Uvicorn** — MIT / BSD Licenses
