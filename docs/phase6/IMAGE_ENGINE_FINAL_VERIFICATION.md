# Phase 6.5A — Image Engine Final Verification (`M0`)

**Date:** 2026-12-25 · **Evidence:** `docs/phase6/evidence/phase65a_m0_verification.json`  
**Swap delta across full matrix:** `3576.38 MB → 3851.88 MB` (`+275.50 MB`)

## 1. PhotoAgent-UGC-Reward-7B-GGUF — 12-Image Matrix
- **Parse reliability:** **`12/12`** (`100%` `ok_answer_tag`)
- **Repeatability (`product_mug`):** `3/5` → `3/5` (`match: true`, `2,278 ms`)
- **Real Z-Image scenes (`6/6`):** `product_mug`, `portrait_editorial`, `landscape_coast`, `text_signage`, `texture_linen`, `indoor_kitchen` — all **`3/5`** (`2,262–4,468 ms`; warm ~`2.28 s`).
- **Deliberately degraded synthetic images (`6/6`):**
  - `1/5`: `blank_gray` (`2288 ms`), `dark_underexposed` (`2280 ms`), `overexposed_flat` (`2276 ms`)
  - `2/5`: `noise_bars` (`2289 ms`), `warm_gradient` (`2279 ms`), `cool_blocks` (`2280 ms`)
- **Honest Limitation:** PhotoAgent cleanly separated flat/degraded images (`1–2/5`) from generated scenes (`3/5`), but produced a narrow `3/5` cluster across the 6 real 512px Z-Image scenes. Do not treat it as a calibrated probability or substitute for `Qwen2.5-VL`.

## 2. SeedVR2 3B — Resolution & Provenance Matrix
| Case | Input | Output | Elapsed | Bytes / Provenance |
|---|---|---|---|---|
| `square_512_to_1024` | `512×512` | **`1024×1024`** | `9,231 ms` | `1,064,892 B` |
| `portrait_512_to_1024` | `512×512` | **`1024×1024`** | `9,103 ms` | `1,264,343 B` |
| `text_512_to_1024` | `512×512` | **`1024×1024`** | `9,234 ms` | `1,457,427 B` |
| `texture_512_to_1024` | `512×512` | **`1024×1024`** | `9,233 ms` | `1,674,706 B` |
| `nonsquare_512x384_to_768` | `512×384` | **`1024×768`** | `6,787 ms` | `490,305 B` (aspect preserved) |
| `api_768_to_1536_provenance` | `768×768` | **`1536×1536`** | `18,181 ms` | `parent_ids=[f4903c9c...]`, `approved_reset=True`, `commercial_inherited=True` |

## 3. Real Failed-Quality Regeneration Loop
- **Fixture-controlled trigger:** `ReviewVerdict.RETRY` (`"too flat lighting"`)
- **Initial real Z-Image asset:** `9f0f3378-736d-4648-ae09-ae3c4cb0bac0`
- **Real `Qwen3-4B` revised prompt:** `"Minimalist cream ceramic mug on oak table with strong directional morning side light casting sharp shadows."`
- **Regenerated real Z-Image asset:** `993dbb45-e229-4cbd-9e2b-08f1942a4247` (**`distinct_ids: true`**)
