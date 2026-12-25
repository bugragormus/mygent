# Phase 6 — Remaining Issues & Deferred Items

1. **Large Model Downloads (`AWAITING APPROVAL`):** No weights were downloaded for `PhotoAgent-UGC-Reward-7B-GGUF` (`~5.16 GB`), `SeedVR2 3B`, `Z-Image Turbo Q6` (`7.87 GB`), or `ChatR-Omni-Image-2.1-Uncensored-MLX-4bit` (`9.91 GB`, `research-only`).
2. **Local Video (`P6.5`):** Deferred pending hardware-appropriate quantized model selection and user approval.
3. **LoRA Training (`P6.7`):** `mflux-train` CLI is present locally, but training jobs require explicit user approval.
4. **Interactive GUI / Screen Recording (`V5`):** Remains `BLOCKED` due to macOS Screen Recording TCC permission in non-interactive shell sessions.
5. **Non-blocking warning:** `StarletteDeprecationWarning` (`httpx` in `TestClient`).
