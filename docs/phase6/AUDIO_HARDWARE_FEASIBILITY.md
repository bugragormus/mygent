# Phase 6.6A — Audio Hardware Feasibility (`M0/M2`)

- **Chipset:** Apple M4 Pro (20-core GPU, Metal 4), **24 GB unified memory**
- **Python:** `3.12.16` · **MLX (`mflux` env):** `0.32.5` · **FFmpeg:** `9.1` · **eSpeak NG:** `1.52.0`
- **Free Disk:** `72 Gi / 460 Gi` (`84%` used)
- **Minimum Free-Disk Reserve:** **`>= 25 GiB`** (leaves `~47 GiB` usable headroom; A+B download is only `~3.3 GiB` → **`~68.7 GiB`** remaining!).

## Estimated Unified Memory Budget (Single Serialized Job)
| Model | Weights | Est. Runtime / Vocoder / Cache | Est. Peak RAM | Fit on 24 GB |
|---|---|---|---|---|
| **Kokoro-82M (`bf16`)** | `0.31 GiB` | `~0.8–1.5 GB` | **`~1.5–2.0 GB`** | **EXCELLENT** |
| **Chatterbox Multilingual (`v3`)** | `~2.98 GiB` | `~2–4 GB` | **`~5–7 GB`** | **VERY GOOD** |
| **Qwen3-TTS 0.6B (`bf16`)** | `1.71 GiB` | `~2–3 GB` | `~4–5 GB` | GOOD (deferred) |
| **Dia 1.6B** | `6.00 GiB` | `~3–5 GB` | `~9–11 GB` | GOOD (deferred) |

Audio models fit **much** more comfortably on M4 Pro 24 GB than video or large diffusion models. All inference remains strictly serialized through `Scheduler.acquire_heavy_slot`.
