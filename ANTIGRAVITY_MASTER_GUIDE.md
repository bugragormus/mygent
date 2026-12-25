# Local AI Creator Studio — Antigravity Master Guide

**Durum:** Başlangıç teknik spesifikasyonu · **Hedef:** Apple Silicon M4 Pro, 24 GB unified memory · **Dil:** Türkçe dokümantasyon, İngilizce kod ve UI (TR/EN yerelleştirmeye hazır). Ürün adı geçicidir.

## 1. Agent'a ana görev

Sen kıdemli macOS, Python ve ML sistemleri mühendisisin. Bu repository içinde lokal çalışan, model-agnostic, multi-agent içerik üretim stüdyosu geliştir. Kullanıcı prompt veya kampanya brief'i verir; sistem planlar, görsel üretir, değerlendirir, gerekirse yeniden üretir ve insan onayına sunar. Öncelik çalışan ve ölçülebilir bir çekirdek sistemdir; sahte demo, hardcoded başarı metrikleri veya çalışmayan UI kontrolleri kabul edilmez. Mevcut dosyaları incele, kullanıcı değişikliklerini koru, küçük doğrulanabilir adımlarla ilerle. Bu belgeyi proje kökünde tut ve her oturumda oku.

### Çalışma protokolü
- İlk iş repository, `sw_vers`, `uname -m`, `system_profiler SPHardwareDataType` (seri numarasını loglama), `df -h`, Xcode/Swift/Python/uv/git sürümlerini kontrol et. Eksik araçları raporla; sistem çapında kurulum, büyük model indirme veya ücretli servis kullanımı öncesi kullanıcı onayı al.
- `docs/STATUS.md`, `docs/DECISIONS.md`, `docs/BENCHMARKS.md` oluştur. Her aşamada değişiklikleri, komutları, gerçek sonuçları, engelleri ve sonraki adımı yaz. Başarısız testleri gizleme.
- Upstream README, model card, lisans ve mevcut API'leri doğrula; sürüm ve model revision pinle. Bilinmeyen CLI flag veya API uydurma. Kullanıcıya sorulması gereken kararları listele, güvenli geri alınabilir kararları kendin al.
- Her milestone sonunda test çalıştır, gerçek çıktıyı göster ve sonraki milestone'a geçmeden kullanıcı onayı iste. İlk oturumda yalnızca M0 ve onay verilirse M1 üzerinde çalış.

## 2. Ürün kapsamı

MVP: model yönetimi, tek görsel üretimi, referanslı karakter profili, brief → plan → prompt → generate → review → retry → human approval akışı, lokal galeri, kaynak izleme. Sonraki sürümler: LoRA eğitim, node workflow editor, takvim, video/ses, remote GPU. Otomatik sosyal medya paylaşımı MVP dışı. Gerçek kişilerin izinsiz taklidi, yanıltıcı reklam/testimonial ve platform kurallarını ihlal eden kullanım desteklenmemeli; sentetik karakter etiketi ve içerik provenance korunmalı.

## 3. Mimari kararlar

- Native SwiftUI + gerektiğinde AppKit; Python 3.11+ (upstream uyumluluğuna göre) ve uv lockfile; FastAPI loopback + WebSocket veya SSE; Pydantic şemaları; SQLite WAL; dosya tabanlı asset storage. LangGraph koşullu akışlar için, ancak basit deterministic state machine ile başlamak kabul edilebilir. Docker/Redis/Postgres zorunlu değil.
- UI → local API → orchestrator → persistent job queue → resource scheduler → isolated inference worker → model adapter → MLX/Metal. UI inference yapmaz. LLM araç çağrıları allowlist ve şema doğrulamasından geçer; model çıktısı komut olarak çalıştırılmaz.
- Tek ağır inference worker aynı anda çalışır. Agent'lar mantıksal roller; ayrı resident LLM gerektirmez. Ağır modelleri süreç bazında izole et, iş bitince gerekirse worker'ı kapat. MLX cache temizliği tek başına bellek boşaltma garantisi değildir.
- API sadece 127.0.0.1, rastgele oturum tokenı, CORS kısıtlı, path traversal koruması. Token/secret Keychain veya güvenli env; loglara yazma. Dış ağ yalnızca açık kullanıcı onayıyla model indirme/opsiyonel servis.

## 4. Model stratejisi ve doğrulama

| Rol | İlk aday | Runtime | Durum |
|---|---|---|---|
| Görsel üretim | Z-Image Turbo | MFLUX | Önce smoke test |
| Alternatif görsel | ChatR Omni MLX 4-bit | MFLUX/MLX | Deneysel; adapter ve lisans doğrula |
| Düzenleme | FLUX.2 Klein 4B | MFLUX | Model bazlı test |
| Planlama | Qwen 4–8B 4-bit | MLX-LM | Küçük modelden başla |
| Görsel değerlendirme | Qwen VL küçük quantized model | MLX-VLM | Structured output testi |
| Reward | PhotoAgent UGC 7B GGUF | Uyumlu runtime | Mimari, projector, preprocessing ve skor API doğrulanmadan entegre etme |
| Upscale | SeedVR2 3B | MFLUX | Sonraki aşama |

Kaynaklar (agent güncel içeriklerini doğrulamalı):
- https://github.com/mflux-community/mflux
- https://huggingface.co/chatrlabs/Qwen-Image-2.1-Uncensored-Omni-Quantized/discussions/14
- https://huggingface.co/VisualInference/ChatR-Omni-Image-2.1-Uncensored-MLX-4bit
- https://huggingface.co/prithivMLmods/PhotoAgent-UGC-Reward-7B-GGUF
- https://github.com/ml-explore/mlx-lm
- https://github.com/Blaizzy/mlx-vlm
- https://github.com/ggml-org/llama.cpp

GGUF bir runtime değildir: diffusion GGUF ile LLM GGUF farklıdır. Özel MLX checkpoint'in MFLUX ile uyumunu model card ve gerçek inference ile kanıtla. ChatR modelinin ticari kullanım hakkı doğrulanana kadar research-only olarak işaretle ve commercial export engelle. Tüm model ve adapter lisanslarını ayrı kaydet. Model registry alanları: id, repo, revision, runtime, architecture, capabilities, quantization, disk_bytes, measured_peak_memory, license, commercial_status (allowed/restricted/unknown), checksum, local_path, validation_status. Remote code çalıştırma varsayılan kapalı; pickle yerine safetensors tercih et. Hugging Face tokenı yalnızca gerektiğinde kullan.

## 5. Donanım ve benchmark (M0–M1)

24 GB toplam bellek OS ile ortaktır; 20–23 GB inference iddiası bu cihazda güvenli çalışma garantisi değildir. ChatR 4-bit bile sınırda olabilir. 6/8-bit indirme varsayılan kapalı. Boş disk alanını ölç, download + cache + geçici dosyalar için yer ayır. İlk testte ağır uygulamaları kapatmayı öner; kullanıcı süreçlerini kendiliğinden sonlandırma.

Önce upstream kurulum komutunu doğrula. Örnek (README ile eşleşirse):
```sh
uv tool install --upgrade mflux
mflux-generate-z-image-turbo --prompt "A ceramic coffee mug on a wooden table, natural window light, smartphone photo" --width 512 --height 512 --seed 42 --steps 9 -q 8
```
Sonra 768×768 ve 1024×1024; her konfigürasyonda 3 deneme, aynı seed/prompt, cold/warm süre, peak RSS, MLX peak memory (API varsa), sistem memory pressure, swap delta, model load süresi, çıktı yolu, hata ve sürümleri kaydet. 512 başarılı olmadan büyütme. Kritik memory pressure, hızlı swap artışı veya OOM durumunda işi durdur ve küçük model/çözünürlük öner. Benchmark sonuçları yoksa UI'da unknown göster. ChatR testini yalnızca model card'ın gerçek komutlarıyla ve ayrı onayla yap.

## 6. Repo yapısı

```text
creator-studio/
  AGENTS.md                 # bu belgenin çalışma kuralları
  desktop/                  # SwiftUI Xcode project
  backend/
    pyproject.toml
    uv.lock
    src/studio/
      api/                  # routes, auth, event stream
      domain/               # typed entities
      adapters/             # mflux, mlx_lm, mlx_vlm, optional gguf
      scheduler/            # admission, worker lifecycle, queue
      agents/               # director, creative, prompt, reviewer
      workflows/            # state graph
      storage/              # sqlite migrations, asset paths
      workers/              # subprocess entry points
    tests/
  docs/                     # status, decisions, benchmarks, API
  scripts/                  # bootstrap, smoke, benchmark, dev
  fixtures/                 # small test assets only
```
Runtime verilerini `~/Library/Application Support/<bundle-id>/` altında, cache'i `~/Library/Caches/<bundle-id>/` altında tut. Model dizini kullanıcı tarafından seçilebilir. Büyük model ve generated asset'leri git'e ekleme.

## 7. Domain ve API sözleşmesi

Entities: Project, Character (fictional identity, consent/provenance, reference assets, appearance, style, optional LoRA), ModelRecord, WorkflowRun, Job, Asset, Review, Approval, AgentConfig. UUID, timestamps, schema version, foreign keys. Asset: parent IDs, prompt, negative prompt (destekleniyorsa), seed, model revision, params, checksum, path, synthetic label, license status. Job: queued/running/succeeded/failed/cancelled/interrupted; attempts, progress, error_code, heartbeat. Workflow state ve job geçişlerini transaction ile sakla; restart sonrası interrupted işleri kullanıcı kararıyla resume/retry et; duplicate output önlemek için idempotency key.

Önerilen API: GET /health, /system, /models, /jobs/{id}, /assets; POST /models/download, /jobs/generate, /jobs/{id}/cancel, /characters, /workflows/run, /assets/{id}/approve; GET /events (SSE). OpenAPI ile sözleşmeyi üret; Swift client gerçek schema ile eşleşsin. Büyük görselleri JSON base64 yerine güvenli dosya endpoint'i ile sun. Progress bilinmiyorsa indeterminate göster. Cancel worker tarafından gerçekten uygulanmalı.

Adapter interface: `probe()`, `capabilities()`, `load(config)`, `generate(request, progress, cancel)`, `unload()`; ayrı `evaluate()` ve `edit()` protokolleri. Unsupported capability açık hata döndürür. CLI subprocess kullanılıyorsa shell=False, arg listesi, timeout, stderr capture, cancellation ve process cleanup zorunlu. Python API doğrulanınca adapter içinde kullan; API değişirse tüm app'i değiştirme.

## 8. Agent workflow

Director brief'i typed ProductionPlan'a dönüştürür (shot list, count, aspect ratio, constraints). Creative rolü çeşitlilik ve karakter bağlamı ekler. Prompt rolü model capability'lerine göre GenerationRequest hazırlar. Generator deterministik araçtır. Reviewer görseli brief ve referansla karşılaştırır; Review JSON: verdict(pass/retry/manual), issues[], evidence[], suggested_changes[], optional scores. Skorlar kalibre edilmedikçe kesin kalite ölçüsü olarak gösterilmez. Consistency reviewer ayrı bir rol olabilir; gerçek kişi biyometrik kimlik tanıma yerine sentetik referans görsellerin görsel tutarlılığını değerlendir.

Akış: plan → validate → generate → evaluate → pass: human review; retry: revise prompt → generate; manual/error: human review. Maksimum 2 retry, kullanıcı tanımlı job/time bütçesi, cancellation her adımda. Her attempt ayrı metadata ile kaydedilir. İnsan onayı olmadan publish yok. Reviewer başarısızsa otomatik onay verme. Tek brief için birden fazla shot sırayla üretilir; model değiştirme maliyetini ölç ve mümkünse batch halinde grupla.

## 9. Native UI gereksinimleri

macOS profesyonel creative tool; NavigationSplitView, toolbar, inspector, keyboard shortcuts, native file picker, dark/light system appearance, erişilebilirlik ve localization keys. Geçici görsel yön: graphite yüzeyler, nötr tipografi, tek kontrollü accent (marka henüz kararlaştırılmadı). Mock değerleri gerçekmiş gibi gösterme.

MVP ekranları: Overview (gerçek job ve memory), Image Studio (prompt, model, seed, size, steps, generate/cancel, preview, inspector), Characters (referans ve profil), Models (download, size, license, capability, validation), Production (brief, shot list, agent events, retry/approve), Library (grid, filtre, metadata, export), Settings (storage, resource limits, runtime status). Loading/empty/error/offline/cancelled durumları tasarla. İleri ekranlar video, training, node editor ancak MVP sonrası. UI backend hazır olmadan tasarlanabilir fakat mock adapter açıkça development-only olmalı.

## 10. Milestones ve kabul kriterleri

- **M0 — Discovery:** ortam raporu, upstream uyumluluk/lisans tablosu, disk ve benchmark planı, repo iskeleti. Kabul: gerçek komut çıktıları ve açık blocker listesi.
- **M1 — Inference POC:** Z-Image tek görsel, benchmark, özel ChatR isteğe bağlı test. Kabul: açılabilen gerçek PNG, metadata, bellek ölçümü ve tekrar çalıştırılabilir script; OOM güvenli hata.
- **M2 — Core:** registry, SQLite migrations, persistent queue, worker isolation, local API. Kabul: gerçek generate/cancel, restart recovery, model unavailable ve disk-full senaryoları testli.
- **M3 — Character & agents:** referans profili, LLM plan, review, bounded retry. Kabul: bir brief'ten en az 3 farklı shot, gerçek değerlendirme, insan onayı ve provenance; PhotoAgent çalışmazsa uyumlu VLM fallback, açık rapor.
- **M4 — Native app:** SwiftUI ekranları, API bağlantısı, gerçek progress ve library. Kabul: Xcode build, launch, UI'dan uçtan uca üretim ve export.
- **M5 — Hardening:** soak test, 10 görsellik batch, crash/restart, security, disk cleanup, accessibility, license inventory. Kabul: memory pressure ve hata raporu, kullanıcı verisi kaybı yok.
- **M6 — Distribution:** Python runtime paketleme stratejisi, signing/notarization (kullanıcı Apple Developer credentials sağlarsa), clean Mac install, offline test. Lisans doğrulanmadan ticari dağıtım yok. Video/LoRA/workflow editor ayrı milestone.

## 11. Test stratejisi

pytest unit: state transitions, prompt validation, retry cap, scheduler admission, adapter capabilities, license gating, path validation. Integration: mock worker deterministic, real worker opt-in, API auth, SSE, SQLite migration, cancellation/restart. Swift XCTest: API decoding, view model states, UI smoke. Real model tests varsayılan CI'da kapalı; local benchmark komutuyla çalışır. Test fixture'ları küçük ve lisanslı. `docs/STATUS.md` içinde her kabul kriterini PASS/FAIL/NOT RUN olarak gerçek kanıtla işaretle.

## 12. İlk oturum talimatı

Bu belgeyi oku. Önce mevcut repo ve cihaz ortamını incele. M0 için `docs/STATUS.md`, `docs/DECISIONS.md`, `docs/BENCHMARKS.md` ve model uyumluluk tablosunu hazırla. MFLUX güncel README ve iki özel Hugging Face model kartını doğrula. İndirilecek dosyaların boyutlarını ve lisanslarını raporla. İlk Z-Image smoke testinin tam komutunu öner ve indirme onayı iste. Kullanıcı onayından sonra M1'i çalıştır. Şimdilik tüm UI'ı veya 10 agent'ı birden yazma. İlk hedef gerçek bir lokal görsel ve ölçülmüş performans. Sonraki oturumlarda bu dosyayı ve status kaydını okuyarak devam et.
