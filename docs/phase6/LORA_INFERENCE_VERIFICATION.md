# Phase 6.7C.2 — Real LoRA-Conditioned Inference Verification

Evidence file: `docs/phase6/evidence/phase67c2_option_a_verified.json`

## Configuration
- **Model:** `flux2-klein-4b-q4` (`794cd159538149ad9830848508c31f0ea7088e58`)
- **Adapter:** `0000016_adapter.safetensors` (`sha256: 9736c847118320c7...`, `rank 4`, `10 pairs`)
- **Fixed parameters:** `512×512`, `4 steps`, seed `7501`, identical prompt

## Measured 4-Way Comparison (Decoded RGB Pixels)

| Case | LoRA Scale | Latency (s) | Bytes | File SHA-256 (prefix) |
|---|---|---:|---:|---|
| `baseline_1` | disabled | 9.59 | 326,570 | `71188933f8e5` |
| `lora_0.6` | `0.6` | 9.57 | 326,977 | `bc5f7da488ef` |
| `lora_1.0` | `1.0` | 10.19 | 329,058 | `def12fff30de` |
| `disabled_again` | disabled | 9.59 | 326,570 | `9427e49d9cc2` |

| Decoded Image Comparison | MAE (RGB 0–255) | RMSE (RGB 0–255) | Changed Pixels (%) |
|---|---:|---:|---:|
| `lora_0.6` vs `baseline_1` | **0.9777** | **2.2606** | **70.41%** |
| `lora_1.0` vs `baseline_1` | **1.7668** | **4.3374** | **78.82%** |
| `lora_1.0` vs `lora_0.6` | **1.1327** | **2.8427** | **74.04%** |
| `disabled_again` vs `baseline_1` | **0.0000** | **0.0000** | **0.00%** |

## Conclusions
1. The trained LoRA genuinely alters decoded output pixels (`70.41%`–`78.82%` of pixels changed).
2. Adapter strength scales the effect proportionally (`1.0` produces ~**1.81×** higher RGB MAE than `0.6`).
3. Disabling the LoRA restores **bit-for-bit identical decoded pixels** (`MAE = 0.0`, `0.0%` changed), proving why decoded-pixel checks matter: PNG metadata alone caused `baseline_1` and `disabled_again` to have different file hashes (`71188933f8e5` vs `9427e49d9cc2`).
4. This confirms technical inference correctness, **not** production character identity consistency.
