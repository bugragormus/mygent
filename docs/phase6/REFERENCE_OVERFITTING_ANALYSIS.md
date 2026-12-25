# Phase 6.7E — Reference Overfitting Analysis & Mitigation

Evidence file: `docs/phase6/evidence/phase67e_benchmark.json`

## Problem Observed in Phase 6.7D
When generating with `ref_01.png` (wearing a navy wool sweater) without explicit clothing separation and negative clothing disambiguation, FLUX.2 Klein 4B tended to carry over the navy sweater into new scenes.

## Mitigation Tested (Within Bounded 18-Image Budget)
1. **Structured `compose_character_prompt()`** ([character_production.py](file:///Users/bugragormus/Desktop/business/mygent/backend/src/studio/domain/character_production.py)): separates stable identity (hair color, eyes, skin) from variable clothing, pose, expression, camera framing, lighting, and product interaction.
2. **Explicit negative contrast on clothing** (e.g. `wearing a crisp crimson silk button-up shirt (NOT a navy sweater)`).
3. **Diverse second reference (`mila_t06.png`, denim jacket full-body)** paired with `ref_01.png` for `multi_ref_2`.

## Real `Qwen2.5-VL` Verification
| Output Image | Visible Hair | Visible Clothing | Visible Setting / Object | Overcame Navy Sweater? |
|---|---|---|---|---|
| `s1_studio_shirt_single_ref.png` | Red hair | **Red button-up shirt** | Neutral background | **YES** |
| `s1_studio_shirt_multi_ref_2.png` | Red hair | **Red satin button-up shirt** | Neutral background | **YES** |
| `s8_product_mug_single_ref.png` | Red hair | **White ribbed sweater** | Kitchen with plants and mug | **YES** |
| `s8_product_mug_multi_ref_2.png` | Red hair | **White ribbed sweater** | Kitchen with plants and window | **YES** |

## Limitations
- `Qwen2.5-VL` observations confirm clothing separation and scene adherence qualitatively, **not** calibrated biometric identity similarity.
- Visual identity fidelity across all 8 scenarios requires owner inspection of `outputs/phase67e/owner-review/index.html`.
