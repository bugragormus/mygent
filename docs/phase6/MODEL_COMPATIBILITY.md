# Phase 6 — Model Compatibility Matrix

| Model ID | Architecture | Adapter | Runtime Installed | Local Weights | Commercial Status | Status |
|---|---|---|---|---|---|---|
| `z-image-turbo-q4` | `s3-dit-z-image-turbo` | `mflux-z-image-turbo` | YES | YES (`5.50 GB`) | `allowed` (Apache-2.0) | **INSTALLED** |
| `flux2-klein-4b-q4` | `flux2-klein-4b` | `mflux-flux2-klein-4b` | YES | YES (`4.30 GB`) | `allowed` (Apache-2.0) | **INSTALLED** |
| `qwen3-4b-4bit` | `qwen3-4b-instruct` | `mlx-lm-planner` | YES | YES (`2.12 GB`) | `allowed` (Apache-2.0) | **INSTALLED** |
| `qwen25-vl-7b-4bit` | `qwen2.5-vl-7b` | `mlx-vlm-reviewer` | YES | YES (`5.27 GB`) | `allowed` (Apache-2.0) | **INSTALLED** |
| `photoagent-ugc-reward-7b-gguf` | `photoagent-ugc-reward-7b-gguf` | `llama-cpp-reward` | **YES (`llama-mtmd-cli 1.1.1`)** | NO (`~5.16 GB`) | `allowed` (MIT) | **AWAITING APPROVAL** |
| `seedvr2-3b` | `seedvr2-3b` | `mflux-seedvr2-upscale` | **YES (`mflux-upscale-seedvr2`)** | NO | Verify upstream | **AWAITING APPROVAL** |
| `z-image-turbo-q6` | `s3-dit-z-image-turbo` | `mflux-z-image-turbo` | YES | NO (`7.87 GB`) | `allowed` (Apache-2.0) | **OPTIONAL** |
| `chatr-omni-2.1-mlx-4bit` | Unverified | None verified | NO | NO (`9.91 GB`) | `research-only` (`403`) | **EXPERIMENTAL / DEFERRED** |
