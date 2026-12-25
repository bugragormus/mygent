# Phase 6.4A — Candidate Comparison & Ranking

Weights: New product value (30%) · Hardware feasibility (25%) · Commercial licensing (20%) · Integration complexity (15%) · Storage efficiency (10%).

| Candidate | Repo | Rev (prefix) | Size (GiB) | Free After (from `61 GiB`) | License | Commercial | Alignment | Shortlist |
|---|---|---|---:|---:|---|---|---|---|
| **Qwen3 8B 4-bit** | `mlx-community/Qwen3-8B-4bit` | `545dc4251c` | **4.306** | **56.69 GiB** | `apache-2.0` | **ALLOWED** | Standard | **A — Recommended Production** |
| **Z-Image Turbo Q6** | `mflux-community/z-image-turbo-mflux-q6` | `d7afd5957d` | 7.867 | 53.13 GiB | `apache-2.0` | **ALLOWED** | Standard | **B — Optional Production** (overlaps Q4) |
| **ChatR Omni Image 2.1 MLX 4-bit** | `VisualInference/ChatR-Omni-Image-2.1-Uncensored-MLX-4bit` | `2f02ad877d` | 9.909 | 51.09 GiB | `other` | **RESEARCH-ONLY** | Uncensored — Upstream Declared | **C — Experimental Research-Only** |
| **FLUX.2 Klein 9B Q4** | `mflux-community/flux2-klein-9b-mflux-q4` | `fcbc7528d6` | 8.886 | 52.11 GiB | `other` | **RESEARCH-ONLY** | Standard | Rejected for commercial export now |
| **Gemma 3 4B IT 4-bit** | `mlx-community/gemma-3-4b-it-4bit` | `93724907d4` | 3.204 | 57.80 GiB | `gemma` | Restricted | Standard | Rejected (custom license; overlaps Qwen3) |
| **Mistral 7B Instruct v0.3 4-bit** | `mlx-community/Mistral-7B-Instruct-v0.3-4bit` | `a4b8f87047` | 3.800 | 57.20 GiB | `apache-2.0` | ALLOWED | Standard | Rejected (superseded by Qwen3 8B for TR/EN & JSON) |

## Shortlist Rationale
- **Option A (`Qwen3-8B-4bit`):** Best overall product upgrade — reuses existing `mlx-lm` runtime, `apache-2.0` commercial rights, meaningful upgrade over `Qwen3-4B-4bit` for Turkish/English ad scripts, structured JSON planning, and prompt revision; only `4.306 GiB`.
- **Option B (`Z-Image Turbo Q6`):** Clean `apache-2.0` upgrade on existing `mflux` runtime, but overlaps `z-image-turbo-q4` (`5.50 GB`) and costs `7.867 GiB`. Optional only.
- **Option C (`ChatR Omni Image 2.1 MLX 4-bit`):** `qwen_image_21` alias exists in installed `mflux 0.25.0`, **but** unverified locally and license is `other` (**strictly research-only** — commercial export must remain blocked with HTTP `403`).
