# Phase 6.5A — Video Download Approval Package (`M7`)

**No video weights have been downloaded.** Explicit owner approval is required before Phase 6.5B.

## Option A (Recommended Safest Start): **Wan 2.1 T2V 1.3B**
- **Repository:** `Wan-AI/Wan2.1-T2V-1.3B` @ `37ec512624d61f7aa208f7ea8140a131f93afc9a` (or `Wan-AI/Wan2.1-T2V-1.3B-Diffusers` @ `0fad780a534b6463e45facd96134c9f345acfa5b`)
- **License:** **Apache-2.0 (`allowed` for commercial use)**
- **Estimated Download:** `~10–16 GiB` (full FP16 weights + T5 encoder + VAE; smaller if quantized MLX snapshot is used)
- **Estimated Remaining Disk:** **`~56–62 GiB`** (well above `25 GiB` reserve)
- **Expected Memory:** **`~10–14 GB`** unified memory peak on M4 Pro 24 GB
- **Conservative First Smoke Test:** `480×832` (or `512×512`), `17–33` frames (`~1–2 s` at `16 fps`), `20` steps, isolated `video-env/`
- **Rollback Plan:** Delete isolated `video-env/` and `~/.cache/mygent/models/wan2.1-t2v-1.3b/`; zero impact on existing image/LLM/VLM/SeedVR2/PhotoAgent pipelines.

## Option B (Product I2V Candidate): **Wan 2.2 TI2V 5B (4-bit)**
- **Repository:** `Wan-AI/Wan2.2-TI2V-5B-Diffusers` @ `b8fff7315c768468a5333511427288870b2e9635`
- **License:** **Apache-2.0 (`allowed` for commercial use)**
- **Advantage:** Animates existing Z-Image & SeedVR2 product photos directly (I2V).
- **Risk:** Tighter 24 GB memory budget; requires 4-bit quantization and isolated conversion step (`~15–20 GiB` peak temporary disk).
- **Recommended Conservative Test:** `480p`, `25–33` frames, `Q4`, `20` steps.

## Approval Question
Which option do you approve for **Phase 6.5B**?
- **Option A:** Isolated `video-env/` + `Wan 2.1 T2V 1.3B` (safest initial video engine)
- **Option B:** Isolated `video-env/` + `Wan 2.2 TI2V 5B` Q4 (product I2V)
- **Both deferred** (stay on image + enhancement + dual-reviewer engine)
