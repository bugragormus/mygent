# Benchmark Results & Resource Management Audit

**Hardware:** MacBook Pro (`Mac16,7`) · Apple M4 Pro (14-core: 10P/4E) · 24 GB Unified Memory · macOS 27.2.1 (`arm64`)  
**Source Evidence:** Verified directly from JSON files in `outputs/benchmarks/` and tool outputs. **No values fabricated.**

## 1. Z-Image Turbo Q4 (`mflux-community/z-image-turbo-mflux-q4`)
Config: `steps=9`, `seed=42`, `--mlx-cache-limit-gb 12`, prompt: *"A ceramic coffee mug on a wooden table, natural window light, smartphone photo"*

| File / Suite | Resolution | Runs (s) | Mean (s) | Peak RSS (MB) | Swap Delta (MB) | Memory Free After (%) | Output Bytes |
|---|---|---|---|---|---|---|---|
| `smoke_512x512_summary.json` *(incl. 5.50 GB download)* | 512×512 | `74.68` *(gen: `21.85`)* | — | `2869.8` | `+697.13` | `45%` | `307,709` |
| `bench_512x512_summary.json` | 512×512 | `22.25`, `22.09`, `22.67` | **`22.34`** | `2664.9–2843.9` | `0.0 / 0.0 / 0.0` | `46–49%` | `307,709` *(identical)* |
| `bench_768x768_summary.json` | 768×768 | `48.31`, `48.20`, `48.12` | **`48.21`** | `2622.5–2625.8` | `+166.56 / 0.0 / 0.0` | `43–46%` | `642,930` *(identical)* |
| `bench_1024x1024_summary.json` | 1024×1024 | `88.14`, `88.49`, `88.17` | **`88.27`** | `2624.0–2627.3` | `0.0 / -8.0 / -8.0` | `50–54%` | `1,116,316–1,116,318` |

## 2. M5 10-Image Soak Test (`outputs/benchmarks/m5_soak_summary.json`)
- **Pipeline:** `FastAPI → SQLite WAL → Single Worker MfluxAdapter → SHA-256 verification`
- **Config:** `10 × 512×512`, `steps=9`, `seed=100..109`
- **Result:** **10/10 succeeded, 0 failed**
- **Total Elapsed:** `218.35 s` (**`21.84 s` / image mean**)
- **Memory Free %:** `53%` start → `55%` end (min `51%`, max `55%`)
- **Swap Used:** `2514.0 MB` start → `2490.0 MB` end (**`-24.0 MB` delta**)

## 3. FLUX.2 Klein 4B Q4 Image-Edit (`outputs/benchmarks/flux2_edit_smoke.metadata.json`)
- **Config:** `512×512`, `steps=4`, `seed=42`, source: `bench_1024x1024_run1.png`
- **Generation Time:** **`33.57 s`** *(total wall time incl. 4.30 GB download: `71.33 s`)*
- **Peak MLX Memory:** **`5.68 GB`** (reported by `mflux`)
- **Peak RSS:** `2,850,881,536 B` (`2.66 GB`) · **Swaps:** `0`
- **Output:** `282,333 B` (`flux2_edit_smoke.png`) — visually verified: smartphone removed, sunset lighting & autumn leaves added.

## 4. MLX-LM & MLX-VLM Smoke Benchmarks
| Model | Tool | Total Wall Time (incl. download) | Throughput | Peak Memory | Result |
|---|---|---|---|---|---|
| `mlx-community/Qwen3-4B-4bit` (`2.12 GB`) | `mlx_lm.generate` | `25 s` | `33.69 tok/s` prompt · **`84.03 tok/s` gen** | **`2.552 GB`** *(reported by `mlx_lm`)* | Valid 3-shot JSON |
| `mlx-community/Qwen2.5-VL-7B-Instruct-4bit` (`5.27 GB`) | `mlx_vlm.generate` | `53 s` | Not printed | **Not measured** | Valid JSON `Review` |

## 5. Disk Footprint
- Initial free disk (M0): `95 Gi` / `460 Gi`
- Current free disk (verified `df -h /`): **`81 Gi` / `460 Gi`** (~`14 Gi` consumed by `uv`, `mflux`, `mlx-lm`, `mlx-vlm`, 4 models, and outputs)

## 6. Measurement Gaps (Honest Assessment)
- **Not measured:** Thermal throttling / CPU-GPU temperature metrics.
- **Not measured:** `Qwen2.5-VL-7B-Instruct-4bit` peak MLX memory & tokens/sec.
- **Not measured:** End-to-end warm latency (without download) for `Qwen3-4B` and `Qwen2.5-VL-7B`.
- **Not measured:** `1024×1024` soak test or mixed multi-model campaign soak (`Qwen3 → Z-Image → Qwen2.5-VL → FLUX.2`).
- **Not measured:** Separate `model_load_s` vs `inference_s` in `benchmark_zimage.py` (only `mflux` sidecar JSON reports `generation_time_seconds`).
- **Architecture risk:** Because `MlxLmPlanner` and `MlxVlmReviewer` run outside `Scheduler` (`workflows/engine.py`), peak unified memory during concurrent user clicks could double (directly correlating with the user's reported system slowdown before the button-disable fix).
