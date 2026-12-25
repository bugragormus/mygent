# Benchmarks — Local AI Creator Studio

Son güncelleme: 2026-12-25  
Cihaz: MacBook Pro (`Mac16,7`) · Apple M4 Pro (14 core) · 24 GB Unified Memory · macOS 27.2.1 (`arm64`)  
Araç: `mflux 0.25.0` · `mlx 0.32.5` · `mlx-metal 0.32.5` · `uv 0.14.0` · Python `3.12`  
Model: `mflux-community/z-image-turbo-mflux-q4` (SHA: `f427e257d8e6ffa03edd4d9ac554a05809da456c`, Apache-2.0, **5.50 GB**)  
Script: [benchmark_zimage.py](../scripts/benchmark_zimage.py) (`--mlx-cache-limit-gb 12 --make-conf`, `shell=False`)

## Konfigürasyon
- **Prompt:** `"A ceramic coffee mug on a wooden table, natural window light, smartphone photo"`
- **Seed:** `42`
- **Steps:** `9`
- **Deneme sayısı:** İlk indirme smoke testi (`1`) + her çözünürlükte `3` ayrı subprocess denemesi.
- **Not:** `peak_rss_mb` `/usr/bin/time -l` çıktısından byte cinsinden okundu. `swap_delta_mb` `sysctl vm.swapusage` farkıdır. MLX ayrı peak API'si CLI üzerinden raporlanmadığından `NOT MEASURED` olarak bırakılmıştır.

## Gerçek Sonuç Tablosu
| Test | Çözünürlük | Run 1 (s) | Run 2 (s) | Run 3 (s) | Ortalama (s) | Peak RSS (MB) | Swap Delta (MB) | Free Mem After (%) | Çıktı Boyutu (B) | Sonuç |
|---|---|---|---|---|---|---|---|---|---|---|
| Smoke (indirme + load dahil) | 512×512 | 74.68 *(gen: 21.85)* | — | — | — | 2869.8 | +697.13 | 45% | 307,709 | PASS |
| Bench | 512×512 | 22.25 | 22.09 | 22.67 | **22.34** | 2664.9–2843.9 | 0.0 / 0.0 / 0.0 | 46–49% | 307,709 (deterministik) | PASS |
| Bench | 768×768 | 48.31 | 48.20 | 48.12 | **48.21** | 2622.5–2625.8 | +166.56 / 0.0 / 0.0 | 43–46% | 642,930 (deterministik) | PASS |
| Bench | 1024×1024 | 88.14 | 88.49 | 88.17 | **88.27** | 2624.0–2627.3 | 0.0 / -8.0 / -8.0 | 50–54% | 1,116,316–1,116,318 | PASS |

## Gözlemler
- Disk kullanımı: `95 Gi` boş → `88 Gi` boş (`uv` + `mflux` + Z-Image Q4 + benchmark PNG'leri toplam ~7 Gi).
- Bellek kararlılığı: 1024×1024 dahil hiçbir denemede kritik memory pressure veya OOM yaşanmadı; boş bellek yüzdesi `%43–54` aralığında kaldı.
- Prompt kalitesi notu: *"smartphone photo"* ifadesi hem 512×512 hem 1024×1024 çıktısında kadraja fiziksel bir telefon yerleştirdi. M3'teki Prompt/Reviewer agent tasarımında bu tür literal ifade tuzakları kontrol edilebilir.
- Ham JSON özetleri: `outputs/benchmarks/smoke_512x512_summary.json`, `bench_{512x512,768x768,1024x1024}_summary.json`, `m5_soak_summary.json` (git dışı).

## M5 — 10 Görsellik Gerçek Soak Testi
- Script: [soak_m5.py](../scripts/soak_m5.py) (`FastAPI → SQLite WAL → tek worker MfluxAdapter`)
- Konfigürasyon: `10 × 512×512`, `steps=9`, `seed=100..109` (`z-image-turbo-q4`)
- Sonuç: **10/10 succeeded, 0 failed** · toplam **`218.35 s`** (ortalama **`21.84 s`** / görsel)
- Bellek kararlılığı: boş bellek `%53 → %55` (en düşük `%51`), swap `2514.0 MB → 2490.0 MB` (**`-24.0 MB` delta**)

## Image-Edit Smoke Test (FLUX.2 Klein 4B Q4)
- Model: `mflux-community/flux2-klein-4b-mflux-q4` (`sha=794cd159538149ad9830848508c31f0ea7088e58`, Apache-2.0, **4.30 GB**)
- Komut: `mflux-generate-flux2-edit` (`512×512`, `steps=4`, `seed=42`, `--mlx-cache-limit-gb 12`)
- Kaynak: `outputs/benchmarks/bench_1024x1024_run1.png` → Çıktı: `outputs/benchmarks/flux2_edit_smoke.png`
- Prompt: *"Warm golden sunset light streaming through the window, cozy autumn atmosphere, remove the smartphone from the table"*
- Sonuç: **PASS** · üretim **`33.57 s`** *(indirme dahil toplam `71.33 s`)* · **Peak MLX: `5.68 GB`** · Peak RSS: `2.66 GB` · **`0` swaps**
- Görsel doğrulama: Kupa ve masa korunarak telefon tamamen kaldırıldı, gün batımı ışığı ve sonbahar yaprakları eklendi.

## Phase 2 — Mixed-Model Real API Soak Test
- Script: [phase2_mixed_soak.py](../scripts/phase2_mixed_soak.py) · Rapor: [RESOURCE_BENCHMARKS.md](phase2/RESOURCE_BENCHMARKS.md)
- Kapsam: `Qwen3-4B-4bit` plan → `Z-Image Turbo Q4` ×2 → `Qwen2.5-VL-7B-Instruct-4bit` ×2 → `FLUX.2 Klein 4B Q4` edit (tümü tek global kilit altında backend API üzerinden)
- Toplam süre: **`78.63 s`** (Kampanya **`63.37 s`**, FLUX.2 edit **`15.18 s`**)
- Peak MLX: Z-Image **`4311.0 MB`**, FLUX.2 edit **`3840.0 MB`**
- Bellek: boş `%71 → %68` · swap delta **`-16.0 MB`** · termal uyarı: **yok**

## M3.7 — 30 Dakikalık Sürdürülebilir Mixed-Model Üretim Testi
- Script: [phase3_soak_30m.py](../scripts/phase3_soak_30m.py) · Rapor: [COMPLETION_REPORT.md](phase3/COMPLETION_REPORT.md)
- Kapsam: `35` döngü (`Qwen3-4B-4bit` → `Z-Image Turbo Q4` → `Qwen2.5-VL-7B-Instruct-4bit` → `FLUX.2 Klein 4B Q4` edit + her 5 döngüde mid-flight cancel testi)
- Süre: **`1835.25 s` (30 dk 35 sn)** (`2026-12-25T02:59:06Z` → `03:29:42Z`)
- Sonuç: **`35 / 35` succeeded, `0` failed** · cancel checks: **`7 / 7` passed**
- Bellek: boş `%74 → %70` (en düşük `%70`) · swap `3975.38 MB → 3871.38 MB` (**`-104.0 MB` delta**)
- Termal (`pmset -g therm`): **termal / performans / CPU güç uyarısı yok**


## Phase 5.1 — Real Graph & Partial 60m Soak Measurements (2026-12-25)
- **Real 3-template graph validation (`scripts/phase5_real_graphs.py`, Apple M4 Pro 24 GB):**
  - `tpl-image-edit`: `36.90 s` (`succeeded`, `n2`: `21.4s`, `n4` FLUX.2: `15.1s`, `Output asset 6b865c53`)
  - `tpl-multi-agent-campaign`: `34.38 s` (`awaiting_human_approval`, `n2` Qwen3: `3.5s`, `n3` Z-Image: `21.4s`, `n4` Qwen2.5-VL: `9.1s`)
  - `tpl-quality-retry`: `29.33 s` (`succeeded`, `n2` Z-Image: `21.0s`, `n3` Qwen2.5-VL: `8.0s`, `n5`: `skipped`, `Output asset b402194a`)
- **Partial 60m soak (`docs/verification/evidence/phase51_soak_60m.json`, stopped at user request after 3 cycles):**
  - `3/3` cycles succeeded, `7/7` operations succeeded, `0` failed, `1/1` cancel check passed (`0.003 s`)
  - Memory free: `62% → 63% → 64% → 63%`
  - Swap: `3584.38 MB → 3584.38 MB` (delta `0.00 MB`)
  - Disk free: `84.21 GB → 84.21 GB`
  - Thermal warnings: none


## Phase 6.2 & 6.3 — PhotoAgent, SeedVR2 3B & Unified 5-Model Pipeline (2026-12-25)
- `PhotoAgent-UGC-Reward-7B-GGUF` (`llama-mtmd-cli 1.1.1`, Q4_K_M + mmproj-q8_0): `9.15 s` smoke (`2/5`), `4.14–4.26 s` real UGC (`3/5`, `ok_answer_tag`).
- `SeedVR2 3B` (`mflux-upscale-seedvr2`, Q4, `--low-ram`, `--vae-tiling`): `9.10 s` (`512×512 → 1024×1024`).
- `tpl-ugc-production-enhanced` (all 5 models + human approval continuation): **`48.29 s`** total (`Qwen3: 3.55s`, `Z-Image: 21.62s`, `Qwen2.5-VL: 9.09s`, `PhotoAgent: 4.26s`, `SeedVR2: 9.10s`).


## Phase 6.5A — M0 Verification Matrix Benchmarks (2026-12-25)
- `PhotoAgent-UGC-Reward-7B-GGUF` (12 images): `12/12` parsed, warm latency `2.26–2.29 s`, repeatability `3/5 == 3/5`, degraded `1–2/5` vs real Z-Image `3/5`.
- `SeedVR2 3B` (`Q4`, `--low-ram`, `--vae-tiling`): `512×512→1024×1024` `9.10–9.23 s`, `512×384→1024×768` `6.79 s`, `768×768→1536×1536` `18.18 s`.
- Swap across full M0 matrix: `3576.38 MB → 3851.88 MB` (`+275.50 MB`).


## Phase 6.6A Note (2026-12-25)
- Research & architecture milestone only; zero audio weights downloaded or locally benchmarked yet. Real audio RTF/latency benchmarks are planned in `docs/phase6/AUDIO_VERIFICATION_PLAN.md` for Phase 6.6B.


## Phase 6.6B — Real Local Audio Benchmarks (2026-12-25)
- `Kokoro-82M-bf16` (EN): `6.95s` / `1.88s` (`RTF=0.270`), `6.17s` / `1.50s` (`RTF=0.242`), cold load `0.03s`.
- `Chatterbox Multilingual V3`: TR ad `11.60s` / `5.86s` (`RTF=0.505`), mixed TR-EN `4.44s` / `2.35s` (`RTF=0.529`), EN `4.32s` / `2.04s` (`RTF=0.473`), synthetic-ref `5.90s` / `4.38s` (`RTF=0.743`).
- FFmpeg 9.1: 2-speaker EN dialogue concat `13.47s`, TR MP3 export `11.60s` (`172 KB`).


## Phase 6.6C — 8-Model Mixed Benchmark & 24 kHz Audio Metrics (2026-12-25)
- **Long-form @ `24,000 Hz`:** EN `40.65s` (`1.95 MB`), TR `36.10s` (`1.73 MB`).
- **TR 2-speaker dialogue (4 segments) @ `24,000 Hz`:** `20.65s` (`991 KB`).
- **8-model sequential benchmark (`phase66c_mixed_benchmark.json`):** `Qwen3+Z-Image+Qwen2.5-VL` `34.85s` · `FLUX.2 Klein` `15.18s` · `PhotoAgent` `4.78s` · `SeedVR2` `9.82s` (`1024×1024`) · `Kokoro` `5.19s` · `Chatterbox` `2.18s` (`RTF=0.908`) · **Swap delta: `+59.62 MB`**.


## Phase 6.6D — Real Unified 12-Node Image + Voice Campaigns (2026-12-25)
- **Campaign A (EN, Kokoro, `2dc154a1`):** `58.20s` to approval pause (`Qwen3: 3.85s`, `Z-Image: 21.84s`, `Qwen2.5-VL: 9.22s`, `PhotoAgent: 4.58s`, `SeedVR2: 10.29s`, `Script: 2.31s`, `Kokoro: 5.17s / RTF 0.58`, `Normalize: 0.25s`, `Export MP3: 0.10s`). Survived restart → `succeeded`.
- **Campaign B (TR, Chatterbox, `f63e6631`):** `54.42s` to approval pause (`Qwen3: 3.71s`, `Z-Image: 21.46s`, `Qwen2.5-VL: 9.10s`, `PhotoAgent: 4.49s`, `SeedVR2: 9.97s`, `Script TR: 2.78s`, `Chatterbox TR: 2.57s / RTF 0.80`, `Normalize: 0.17s`, `Export MP3: 0.09s`) → `succeeded`.
- **Real cancellation (`M9`):** `0.855s` termination, partial output cleaned.
