# License & Provenance Inventory

Son güncelleme: 2026-12-25

Bu belge, yerel olarak kurulu veya model registry'de tanımlı tüm bileşenlerin lisans ve ticari kullanım durumlarını listeler. Ticari kullanım hakkı doğrulanmamış hiçbir model/asset için commercial export açılmaz.

## Runtimes & Araçlar
| Bileşen | Sürüm | Lisans | Kaynak |
|---|---|---|---|
| `uv` | `0.14.0` | Apache-2.0 / MIT (dual) | https://github.com/astral-sh/uv |
| `mflux` | `0.25.0` | Apache-2.0 | https://github.com/mflux-community/mflux |
| `mlx-lm` | `0.32.2` | MIT | https://github.com/ml-explore/mlx-lm |
| `mlx-vlm` | `0.8.6` | MIT | https://github.com/Blaizzy/mlx-vlm |
| `fastapi` / `uvicorn` / `pydantic` | `0.168.4` / `0.58.0` / `2.14.4` | MIT / BSD-3 / MIT | `backend/uv.lock` |

## Modeller
| Model ID | Repo / Revision | Boyut | Lisans | Commercial Status | Doğrulama |
|---|---|---|---|---|---|
| `z-image-turbo-q4` | `mflux-community/z-image-turbo-mflux-q4` (`f427e257...`) | **5.50 GB** | Apache-2.0 | `allowed` | PASS (M1/M2/M5) |
| `z-image-turbo-q6` | `mflux-community/z-image-turbo-mflux-q6` (`d7afd595...`) | **7.87 GB** | Apache-2.0 | `allowed` | İndirilmedi |
| `flux2-klein-4b-q4` | `mflux-community/flux2-klein-4b-mflux-q4` (`794cd159...`) | **4.30 GB** | Apache-2.0 | `allowed` | **PASS** (`33.57 s`, `5.68 GB peak MLX`) |
| `qwen3-4b-4bit` | `mlx-community/Qwen3-4B-4bit` (`4dcb3d10...`) | **2.12 GB** | Apache-2.0 | `allowed` | PASS (M3) |
| `qwen2.5-vl-7b-4bit` | `mlx-community/Qwen2.5-VL-7B-Instruct-4bit` (`fdcc572e...`) | **5.27 GB** | Apache-2.0 | `allowed` | PASS (M3) |
| `chatr-omni-2.1-mlx-4bit` | `VisualInference/ChatR-Omni-Image-2.1-Uncensored-MLX-4bit` | ~10.6 GB | Doğrulanmadı | `unknown` (**research-only, commercial export HTTP 403**) | İndirilmedi |

## Güvenlik & Gizlilik Kontrolleri (M5)
- Loopback API yalnızca `127.0.0.1`.
- Rastgele oturum tokenı (`secrets.token_urlsafe`), sabit zamanlı doğrulama (`secrets.compare_digest`), loglara yazılmaz.
- Restricted CORS, `shell=False`, allowlist subprocess argümanları, `--trust-remote-code` varsayılan kapalı.
- Path traversal koruması (`safe_resolve`) ve SHA-256 asset doğrulaması.
- Tüm sentetik çıktılarda `synthetic_label=true` provenance alanı korunur.


## Phase 6 Detected Local Runtimes (2026-12-25)
- `llama.cpp` (`llama-cli`, `llama-mtmd-cli` `version 1.1.1 build 12977`) — MIT (installed via Homebrew)
- `ffmpeg 9.1` — LGPL/GPL (installed via Homebrew)
- `eSpeak NG 1.52.0` — GPL-3.0 (installed via Homebrew)
- `mflux-upscale-seedvr2`, `mflux-lora-library`, `mflux-train` — Apache-2.0 (`mflux 0.25.0`)


## Phase 6.2 & 6.3 Verified Model Artifacts (2026-12-25)
| Model ID | Repo / Revision | Size | License | Commercial Status | Verification |
|---|---|---|---|---|---|
| `photoagent-ugc-reward-7b-gguf` | `prithivMLmods/PhotoAgent-UGC-Reward-7B-GGUF` (`d62a7a64...`) | `5.159 GiB` | MIT | `allowed` | **PASS** (SHA-256 + real `llama-mtmd-cli` inference) |
| `seedvr2-3b` | `numz/SeedVR2_comfyUI` (`09ced710...`) | `6.784 GiB` | Apache-2.0 | `allowed` | **PASS** (SHA-256 + real `mflux-upscale-seedvr2` `512→1024`) |


## Phase 6.5A Video Research License Notes (2026-12-25 — Not Downloaded)
- `Wan-AI/Wan2.1-T2V-1.3B` / `Wan2.1-T2V-1.3B-Diffusers`: **Apache-2.0** (`allowed`)
- `Wan-AI/Wan2.2-TI2V-5B-Diffusers`: **Apache-2.0** (`allowed`)
- `Lightricks/LTX-Video`: **`license:other`** (LTX Model License; revenue threshold review required before commercial export)


## Phase 6.6A Audio Research License Notes (2026-12-25 — Not Downloaded)
- `mlx-community/Kokoro-82M-bf16` (`a71e4d38...`): **Apache-2.0** (`allowed`)
- `ResembleAI/chatterbox` (`5bb1f6ee...`): **MIT** (`allowed`)
- `mlx-community/Qwen3-TTS-12Hz-0.6B-Base-bf16` / `1.7B-Base-bf16`: **Apache-2.0** (`allowed`, no official `tr`)
- `mlx-community/Dia-1.6B` / `KittenML/kitten-tts-nano-0.1`: **Apache-2.0** (`allowed`)


## Phase 6.6B Installed Audio Artifacts (2026-12-25)
| Model ID | Repo / Revision | Installed Size | License | Commercial Status | Verification |
|---|---|---|---|---|---|
| `kokoro-82m-bf16` | `mlx-community/Kokoro-82M-bf16` (`a71e4d38...`) | `327 MB` | Apache-2.0 | `allowed` | **PASS** (SHA-256 + real EN TTS) |
| `chatterbox-mtl-v3` | `ResembleAI/chatterbox` (`5bb1f6ee...`) | `3.0 GB` | MIT | `allowed` | **PASS** (SHA-256 + real TR/EN/synth-ref TTS) |
