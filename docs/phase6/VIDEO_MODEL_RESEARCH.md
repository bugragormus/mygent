# Phase 6.5A — Local Video Model Research (`M1`)

**Date:** 2026-12-25 · **Hardware:** Apple M4 Pro (20-core GPU, Metal 4), 24 GB unified memory, `72 Gi` free disk  
**No video weights downloaded or installed.** All data below distinguishes primary-source metadata from estimates.

## Researched Candidates
| Candidate | Params | T2V | I2V | Audio | License | Pinned Repo / SHA | Apple Silicon Runtime |
|---|---|---|---|---|---|---|---|
| **Wan 2.1 T2V 1.3B** | 1.3B DiT + T5 text enc + VAE | YES | NO | NO | **Apache-2.0** (`allowed`) | `Wan-AI/Wan2.1-T2V-1.3B-Diffusers` @ `0fad780a...` | `ml-explore/mlx-examples/video/wan2.1` or `Blaizzy/mlx-video` |
| **Wan 2.2 TI2V 5B** | 5B DiT + T5 text enc + VAE | YES | YES | NO | **Apache-2.0** (`allowed`) | `Wan-AI/Wan2.2-TI2V-5B-Diffusers` @ `b8fff731...` | `Blaizzy/mlx-video` (4-bit/8-bit required on 24 GB) |
| **LTX-Video / LTX-2** | 2B–13B DiT + Gemma/T5 enc | YES | YES | LTX-2 only | `license:other` (LTX Model License; <$10M revenue) | `Lightricks/LTX-Video` @ `8984fa25...` | `appautomaton/ltx-video-mlx` / `Blaizzy/mlx-video` |
| **Lance 3B Video MLX** | 3B | YES | Limited | NO | Verify per repo | Community MLX ports | Experimental |

## Key Notes
- **Wan 2.1 1.3B (Apache-2.0)** has the cleanest permissive license and lowest unified memory footprint (~10–14 GB peak in MLX).
- **Wan 2.2 TI2V 5B (Apache-2.0)** adds native Image-to-Video (product animation!), but requires 4-bit/8-bit quantization on 24 GB unified memory and careful frame/resolution limits.
- **LTX-Video** root repository holds `209.91 GiB` of multi-variant files; individual quantized safetensors subsets are required and its custom license requires revenue-tier review before commercial export.
