# Phase 6.7B — Priority A: FLUX.2 Klein 4B Multi-Reference Verification

Evidence file: `docs/phase6/evidence/phase67b_multiref.json`

## Configuration
- **Model:** `flux2-klein-4b-q4` (`794cd159538149ad9830848508c31f0ea7088e58`, pinned local snapshot)
- **Offline mode:** `HF_HUB_OFFLINE=1`
- **Resolution / steps / seed:** `512×512`, `4 steps`, seed `7201`
- **Synthetic references:** Generated locally with `z-image-turbo-q4` (`512×512`, `9 steps`): `ref_01.png` (`21.21s`), `ref_02.png` (`21.81s`).

## Measured Results

| Case | References | Latency (s) | Peak MLX Memory (MB) | Output Bytes | Output SHA-256 (prefix) |
|---|---|---:|---:|---:|---|
| `prompt_only` | 0 | 9.78 | 3358.7 | 447997 | `cbf1e946c2fde626` |
| `single_ref` | 1 (`ref_01.png`) | 14.73 | 3471.4 | 448579 | `e5714181275dc60f` |
| `multi_ref_2` | 2 (`ref_01.png`, `ref_02.png`) | 20.50 | 3594.2 | 436815 | `3900418c41a5fc74` |

- **Swap before / after:** `5037.81 MB` → `5639.19 MB`
- **Distinct outputs:** All 3 cases produced unique SHA-256 hashes.

## Limitation
Visual identity consistency is subjective and not numerically guaranteed by FLUX.2 Klein 4B reference conditioning. Human visual comparison of the generated images under `outputs/phase67b/multiref/` (gitignored) is required before claiming identity consistency quality.
