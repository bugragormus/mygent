# Phase 6.7A — LoRA Model Compatibility Matrix (`M4`)

| Candidate Model | Installed? | Inference | LoRA Loading | Training Adapter (`mflux 0.25.0`) | License | Extra Download |
|---|---|---|---|---|---|---|
| **`z-image-turbo-q4`** | **YES (`5.50 GB`)** | YES | YES (`z_image_lora_mapping.py`) | **YES** (`z_image_training_adapter.py`, default `train.json`) | Apache-2.0 | **None** |
| **`flux2-klein-4b-q4`** | **YES (`4.30 GB`)** | YES (`--image-paths` multi-ref) | YES (`--lora`, `--bake-lora`) | **YES** (`flux2_base` & `flux2_edit_training_adapter.py`) | Apache-2.0 | **None** |
| `flux2-klein-base-4b` | NO | Supported | YES | YES (`flux2_base_training_adapter.py`) | Apache-2.0 | Deferred |
| `z-image` (Base) | NO | Supported | YES | YES | Apache-2.0 | Deferred |

**Key takeaway:** Full-model fine-tuning is out of scope. Both **already installed** Apache-2.0 models have native LoRA loading **and** training adapters in `mflux 0.25.0` — **zero base model downloads required** for initial smoke testing.
