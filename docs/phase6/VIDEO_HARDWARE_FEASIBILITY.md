# Phase 6.5A — Video Hardware Feasibility (`M2`)

## Live Machine Measurements (2026-12-25)
- **Chipset:** Apple M4 Pro, **20 GPU cores**, **Metal 4**
- **Unified Memory:** **24 GB** (`25,769,803,776` bytes; `~344k` free pages at probe)
- **Swap:** `3576.38 MB` used / `5120.00 MB` total
- **Installed MLX (`mflux` env):** `0.32.5` · **Python:** `3.12.16` · **FFmpeg:** `9.1`
- **Free Disk:** **`72 Gi / 460 Gi`** (`84%` used)

## Full-Pipeline Memory Budget (24 GB Unified Memory)
macOS + background apps typically reserve `4–6 GB`, leaving **`~16–18 GB` safe ceiling** for a single serialized heavy worker:

| Candidate | Est. DiT (quantized) | Text Encoder (T5/Gemma) | VAE + Latents + Attention | Est. Peak | Verdict on 24 GB |
|---|---|---|---|---|---|
| **Wan 2.1 T2V 1.3B** (FP16/Q8) | ~2.6–5.2 GB | ~4–6 GB (Q4/Q8) | ~3–4 GB | **~10–14 GB** | **FEASIBLE (Safe)** |
| **Wan 2.2 TI2V 5B** (Q4) | ~3.5–5.0 GB | ~4–6 GB (Q4) | ~4–5 GB | **~12–16 GB** | **FEASIBLE WITH Q4 + 480p** |
| **LTX-2 / LTX-Video 2B** (Q4/Q8) | ~2.0–4.5 GB | ~4–7 GB | ~3–5 GB | **~12–17 GB** | **TIGHT (license review needed)** |
| Full FP16 14B / HunyuanVideo | >24 GB | ~10 GB | >10 GB | **>40 GB** | **REJECTED (OOM)** |

## Minimum Free-Disk Reserve Policy
- Maintain **`>= 25 GiB` free disk** at all times after downloads and temporary conversion caches.
- Current `72 Gi` free leaves **`~47 GiB`** usable headroom for one approved video model + conversion cache.
