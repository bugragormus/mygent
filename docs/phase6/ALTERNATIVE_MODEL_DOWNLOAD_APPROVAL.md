# Phase 6.4A — Exact Download Approval Table (M13)

> **NO weights were downloaded in Phase 6.4A.** Each option below may be approved independently. Current free disk: **`61.00 GiB`** (minimum reserve: **`30.00 GiB`**).

| Option | Repository | Full Immutable Revision | Primary Size (GiB) | Free After Install | Runtime | License / Commercial | Rollback |
|---|---|---|---:|---:|---|---|---|
| **A (Recommended)** | `mlx-community/Qwen3-8B-4bit` | `545dc4251c05440727734bcd94334791f6ab0192` | **4.306** (`4,623,784,971 B`) | **56.69 GiB** | Existing `mlx-lm` | `apache-2.0` / **ALLOWED** | Delete HF cache folder; keep `qwen3-4b-4bit` |
| **B (Optional)** | `mflux-community/z-image-turbo-mflux-q6` | `d7afd5957de989f71b51108a70cb764ad2c2166c` | **7.867** (`8,447,546,725 B`) | **53.13 GiB** | Existing `mflux` | `apache-2.0` / **ALLOWED** | Delete HF cache folder; keep `z-image-turbo-q4` |
| **C (Experimental)** | `VisualInference/ChatR-Omni-Image-2.1-Uncensored-MLX-4bit` | `2f02ad877d551717c1e203d62e386ccf58ea6c2e` | **9.909** (`10,639,732,228 B`) | **51.09 GiB** | Existing `mflux` (`qwen_image_21` unverified) | `other` / **RESEARCH-ONLY** | Delete HF cache folder; export stays `403` |
| **D (Defer All)** | None | — | **0.000** | **61.00 GiB** | — | — | Keep 8 installed models |

## First Real Smoke Test per Option (Phase 6.4B)
- **Option A (`Qwen3-8B-4bit`):** Turkish + English ceramic coffee mug ad script + strict JSON campaign plan vs `Qwen3-4B-4bit` baseline (latency, swap, JSON validity).
- **Option B (`Z-Image Turbo Q6`):** `512×512` & `1024×1024` portrait/product comparison vs `z-image-turbo-q4` (same prompt/seed).
- **Option C (`ChatR Omni 2.1`):** Ordinary lawful studio portrait/product T2I + edit test under `HF_HUB_OFFLINE=1` + verify commercial export returns HTTP `403`.
