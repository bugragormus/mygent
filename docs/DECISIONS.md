# Architectural Decisions — Local AI Creator Studio

## ADR-001: Python ve Bağımlılık Yönetimi (`uv`, Python 3.11/3.12)
- **Tarih:** 2026-12-25
- **Durum:** Önerildi (kurulum onayı bekleniyor)
- **Bağlam:** Sistemdeki Python `3.9.6`. `mlx-lm` ve modern `mlx` paketleri Python >= 3.11 istiyor; `mlx-vlm` >= 3.10.
- **Karar:** `uv` ile izole Python 3.12 ortamı ve `backend/uv.lock` lockfile kullanılacak. Sistem Python'u değiştirilmeyecek.

## ADR-002: İlk Görsel Üretim Adayı (Z-Image Turbo Q4 via MFLUX)
- **Tarih:** 2026-12-25
- **Durum:** Kabul edildi ve doğrulandı (M1 PASS)
- **Bağlam:** `mflux-community/z-image-turbo-mflux-q4` (`sha=f427e257d8e6ffa03edd4d9ac554a05809da456c`) Apache-2.0 lisanslıdır ve exact HF API boyutu **5.50 GB**'dır (Q6: 7.87 GB).
- **Karar:** 24 GB unified memory üzerinde güvenli çalışma payı için varsayılan M1/MVP modeli olarak Q4 seçildi; 512/768/1024 benchmark'larının tamamı OOM veya kritik memory pressure olmadan geçti. Q6 ileride kalite karşılaştırması için opsiyonel tutulabilir.

## ADR-003: ChatR Omni MLX 4-bit Lisans ve İzolasyon Politikası
- **Tarih:** 2026-12-25
- **Durum:** Kabul edildi
- **Bağlam:** `VisualInference/ChatR-Omni-Image-2.1-Uncensored-MLX-4bit` yaklaşık 10.6 GB (4-bit transformer) ve community porttur (`chatrlabs/Qwen-Image-2.1-Uncensored-Omni-Quantized` #14). Ticari lisans şartları henüz net doğrulanmamıştır.
- **Karar:** Model `commercial_status: unknown` / `research-only` olarak işaretlenecek, commercial export kapalı tutulacak ve M1'de yalnızca ayrı kullanıcı onayıyla test edilecektir.

## ADR-004: PhotoAgent UGC Reward 7B GGUF
- **Tarih:** 2026-12-25
- **Durum:** Ertelendi (M3)
- **Bağlam:** `prithivMLmods/PhotoAgent-UGC-Reward-7B-GGUF`, `Qwen2.5-VL-7B-Instruct` tabanlıdır ve `llama.cpp` (`llama-mtmd-cli`) ile hem ana GGUF hem de `mmproj` dosyasını gerektirir.
- **Karar:** M0/M1 kapsamı dışında tutulacak. M3'te çalışmazsa `mlx-vlm` uyumlu küçük VLM fallback olarak kullanılacak.

## ADR-005: Tek Ağır Inference Worker
- **Tarih:** 2026-12-25
- **Durum:** Kabul edildi ve tüm runtime'lara genişletildi (Phase 2)
- **Bağlam:** 24 GB unified memory OS ile paylaşılıyor.
- **Karar:** `Scheduler.acquire_heavy_slot()` global kilidi `MfluxAdapter`, `MlxLmPlanner` ve `MlxVlmReviewer` arasında paylaşılacak; aynı anda hiçbir iki ağır MLX subprocess üst üste çalışmayacak.

## ADR-006: Açık Mimari Yönlendirme ve Export Politikası (Phase 2)
- **Tarih:** 2026-12-25
- **Durum:** Kabul edildi ve doğrulandı
- **Karar:** `MfluxAdapter` her `ModelRecord.architecture` değerini açık CLI'a yönlendirir; doğrulanmamış mimariler (`chatr-omni-2.1-mlx-4bit`) açık `UNSUPPORTED_ARCHITECTURE` hatası döndürür. Ticari export yalnızca `GET /assets/{id}/export?mode=commercial` üzerinden `commercial_status == allowed` olduğunda açılır; dahili önizleme (`GET /assets/{id}/file`) ve `mode=internal` lisans header'larıyla korunur.

## ADR-007: Native SwiftUI Visual Workflow DAG Engine (Phase 5)
- **Tarih:** 2026-12-25
- **Durum:** Kabul edildi ve doğrulandı
- **Karar:** WebView tabanlı node editörü yerine saf native SwiftUI `Canvas` kullanılacak. Grafik kenarları zorunlu DAG olarak doğrulanır (keyfi döngüler `CYCLE_DETECTED` ile reddedilir); tekrarlar yalnızca `bounded_retry` (`<= 3`) ile sınırlıdır. Mevcut v5 `workflow_definitions` geriye uyumluluğu korunur.


## Phase 5.1 Decisions (2026-12-25)
- **Conditional `tpl-quality-retry` contract:** Added optional `image: PortType.IMAGE` input to `conditional` node so the `true` branch forwards a typed `asset_id` (validated against SQLite by `asset_output`) rather than the upstream `review` dict.
- **Template re-seeding:** `GraphsStore.seed_templates()` uses `INSERT OR REPLACE` strictly for `is_template = 1` rows so existing databases automatically pick up fixed built-in template contracts without touching user workflows.
- **Honest gate classification:** Phase 5.1 is marked **`CONDITIONAL`** (not `COMPLETE`) because V5 Screen Recording TCC remains `BLOCKED` and V7 60-minute soak was stopped early at user request (`DEFERRED`).


## Phase 6 Decisions (`P6.0–P6.1`, 2026-12-25)
- **Live runtime probing over static flags:** `llama-cpp-reward` and `mflux-seedvr2-upscale` report `installed` dynamically via `_find_binary()` instead of hardcoded booleans, accurately reflecting locally installed `llama-mtmd-cli 1.1.1` and `mflux-upscale-seedvr2`.
- **No speculative downloads or fake media nodes:** Video (`P6.5`), Audio (`P6.6`), Enhancement (`P6.3`), and Reward (`P6.2`) remain gated behind real downloaded models and explicit user approval.


## Phase 6.2 & 6.3 Decisions (2026-12-25)
- **Exact MFLUX SeedVR2 repo:** Resolved verbatim from installed `mflux 0.25.0` `model_config.py` → `numz/SeedVR2_comfyUI` (`Apache-2.0`, SHA `09ced71023636e9bc8cdf9cdecfb2625d1e691e8`).
- **Zero-dependency PNG parsing:** Replaced `PIL.Image` import with stdlib `read_png_dimensions()` so no extra package needed to be installed in `backend/.venv`.
- **Enhanced asset FK & approval reset:** Upscaled assets reuse `src.job_id` to satisfy SQLite FK constraints, link `parent_ids=[src.id]`, inherit `commercial_status`, and reset `approved=False`.
- **User visual sign-off:** Recorded owner manual testing as `USER-VERIFIED` while keeping automated TCC screenshots & VoiceOver explicitly separate.


## Phase 6.5A Decisions (2026-12-25)
- **Isolated video runtime:** Future video inference must run in a dedicated `video-env/` venv so working `mflux 0.25.0`, `mlx-lm 0.32.2`, `mlx-vlm 0.8.6`, and `llama.cpp 1.1.1` environments remain untouched.
- **Ranked candidates:** Prefer Apache-2.0 `Wan 2.1 T2V 1.3B` (safest initial) or `Wan 2.2 TI2V 5B Q4` (product I2V) over custom-licensed `LTX-Video` (`license:other`).
- **Minimum free-disk reserve:** Keep `>= 25 GiB` free disk at all times.


## Phase 6.6A Decisions (2026-12-25)
- **Defer Phase 6.5B Video:** Preserved all Phase 6.5A video research; prioritize lightweight local audio/voice first.
- **Select Kokoro-82M + Chatterbox Multilingual v3:** Verified `Qwen3-TTS` and `Kokoro-82M` do **not** officially list Turkish (`tr`), whereas `Chatterbox Multilingual` (`MIT`) explicitly supports `tr` + cross-lingual voice cloning.
- **Isolated `audio-env/`:** All future audio runtime deps stay isolated from `mflux`, `mlx-lm`, `mlx-vlm`, and `llama.cpp`.


## Phase 6.6B Decisions (2026-12-25)
- **Isolated `audio-env/` worker:** Executed via cancellable subprocess (`audio-env/worker.py`) under `Scheduler.acquire_heavy_slot` so `backend/.venv`, `mflux`, `mlx-lm`, `mlx-vlm`, and `llama.cpp` remain untouched.
- **Offline Kokoro:** Pre-installed `en_core_web_sm==3.8.0` directly via `uv` and uninstalled unused `spacy-curated-transformers` (`torch 2.16` `torch.jit.script` incompatibility).
- **Chatterbox V3 MLX loading:** Written V3 vocab sizes (`2454`/`8194`) into local `config.json`, converted `conds.pt` → `conds.safetensors` with derived `prompt_feat_len`/`prompt_token_len`, and invoked `model.eval()` for inference-mode `BatchNorm` during `ref_audio` conditioning.


## Phase 6.6C Decisions (2026-12-25)
- **Explicit sample rate in `loudnorm`:** Always pass `-ar <target_sr>` (default source native rate `24 kHz`, optional `48 kHz`) to prevent FFmpeg `loudnorm` from upsampling outputs to `192 kHz`.
- **Restrictive reference rights & archival:** Custom reference voices default to `commercial_allowed=False` when omitted; referenced voice profiles cannot be hard-deleted (`409 PROFILE_IN_USE`).


## Phase 6.6D Decisions (2026-12-25)
- **Upsert built-in templates safely:** Replaced `INSERT OR REPLACE` with `INSERT ... ON CONFLICT(id) DO UPDATE SET ...` in `GraphsStore.seed_templates()` to eliminate SQLite `ON DELETE CASCADE` loss of `graph_runs` on backend restart.
- **Single audio execution path:** Extracted `AudioExecutionService` (`backend/src/studio/audio/service.py`) shared by API, agents, and graph nodes with `hold_scheduler` flag preventing recursive scheduler lock deadlocks.


## Phase 6.7A Decisions (2026-12-25)
- **Record owner audio acceptance explicitly as `USER-VERIFIED`** without conflating it with automated GUI/VoiceOver or the Phase 6.9 technical backlog.
- **Prioritize multi-ref FLUX.2 & safe LoRA loading before training:** Zero base model downloads required because `z-image-turbo-q4` and `flux2-klein-4b-q4` both ship native training adapters in `mflux 0.25.0`.
- **Keep combined image+audio approval scope & commercial packaging flagged as release-blocking.**
