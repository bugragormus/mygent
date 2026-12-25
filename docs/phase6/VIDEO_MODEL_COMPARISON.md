# Phase 6.5A.1 — Refreshed Video Model Comparison & Hardware Feasibility

**Audit Date:** 2026-12-25 · **Baseline:** `ce561df` · **Actual Free Disk:** **`45.00 GiB / 460 GiB`** (**`15.00 GiB`** budget above mandatory **`30.00 GiB` reserve**) · **Swap:** `4044.69 MB` · **FFmpeg:** `9.1`

> Note: After Phase 6.4B installed `Qwen3-8B-4bit` (`4.306 GiB`) and `ChatR Omni 2.1` (`9.909 GiB`), free disk dropped from `61 GiB` to **`45 GiB`**. Zero video weights were downloaded in this refresh.

| Candidate | Repo | License | Size (GiB) | Free After (from `45 GiB`) | Fits `30 GiB` Reserve? | Verdict |
|---|---|---|---:|---:|---|---|
| **Wan 2.1 T2V 1.3B** | `Wan-AI/Wan2.1-T2V-1.3B-Diffusers` | `apache-2.0` | 26.948 | 18.05 GiB | **NO** | Rejected (too large + T2V-only) |
| **Wan 2.2 TI2V 5B** | `Wan-AI/Wan2.2-TI2V-5B-Diffusers` | `apache-2.0` | 31.854 | 13.15 GiB | **NO** | Rejected (too large) |
| **Wan 2.2 TI2V 5B MLX Q8** | `Anes1032/Wan2.2-TI2V-5B-mlx-q8` | `apache-2.0` | 18.236 | 26.76 GiB | **NO** | Rejected (exceeds 15 GiB budget) |
| **LTX-Video 0.9.7 Distilled** | `Lightricks/LTX-Video-0.9.7-distilled` | `other` | 44.595 | 0.40 GiB | **NO** | Rejected (infeasible) |
| **Lance 3B Video BF16** | `mlx-community/Lance-3B-Video-bf16` | `apache-2.0` | 14.564 | 30.44 GiB* | **NO (temp/env)** | Rejected (no temp/swap headroom) |
| **Wan 2.2 Fun 5B InP Turbo INT4** | `bahae98/Wan2.2-Fun-5B-InP-Turbo-int4-mlx` | **`other`** | 5.370 | 39.63 GiB | YES (disk only) | **Unverified third-party / unclear license** |

\* Leaves only `0.44 GiB` above the `30 GiB` reserve before isolated Python env, temp download files, and swap.
