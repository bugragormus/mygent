# Phase 6.5A — Ranked Video Model Comparison (`M3`)

## Candidate A — Safest Initial Video Engine: **Wan 2.1 T2V 1.3B**
- **Why #1 for safety:** Lowest unified memory peak (`~10–14 GB`), **Apache-2.0** commercial-safe license, official reference port in `ml-explore/mlx-examples/video/wan2.1` and `Blaizzy/mlx-video`.
- **Trade-off:** Text-to-video only (no native image-to-video conditioning for animating existing product stills).

## Candidate B — Product-Oriented Video Engine: **Wan 2.2 TI2V 5B (Quantized Q4)**
- **Why #1 for product/UGC workflows:** Supports **Image-to-Video (I2V)** directly on generated & SeedVR2-upscaled product stills, **Apache-2.0** commercial-safe license, active `Blaizzy/mlx-video` support.
- **Trade-off:** Tighter 24 GB unified memory budget (`~12–16 GB` peak at 480p / short 2–3s clips), slower step times, requires 4-bit quantization and isolated conversion step.

## Deferred / Rejected
- **LTX-Video / LTX-2:** Custom `LTX Model License` (`license:other`, revenue threshold) — requires explicit legal review before commercial export.
- **14B+ / FP16 CUDA-only video DiTs:** Rejected (exceed 24 GB unified memory).
