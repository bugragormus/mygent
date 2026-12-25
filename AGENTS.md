# Local AI Creator Studio — Agent Çalışma Kuralları

Bu repository için ana teknik spesifikasyon: [ANTIGRAVITY_MASTER_GUIDE.md](ANTIGRAVITY_MASTER_GUIDE.md). Her oturumda önce o belgeyi ve [docs/STATUS.md](docs/STATUS.md) dosyasını oku.

## Temel Kurallar
1. **Öncelik:** Çalışan, ölçülebilir çekirdek sistem. Sahte demo, hardcoded başarı metrikleri veya çalışmayan UI kontrolleri yok.
2. **Adım disiplini:** Her milestone sonunda test çalıştır, gerçek çıktıyı göster ve sonraki milestone'a geçmeden kullanıcı onayı al.
3. **Onay gerektiren işlemler:** Sistem çapında kurulum (`uv`, `brew` paketleri vb.), büyük model indirme ve ücretli servis kullanımı öncesi açık kullanıcı onayı al.
4. **Güvenlik ve gizlilik:**
   - API yalnızca `127.0.0.1`, rastgele oturum tokenı, kısıtlı CORS, path traversal koruması.
   - `shell=False`, allowlist + Pydantic şema doğrulaması.
   - Remote code çalıştırma varsayılan kapalı; safetensors tercih et.
   - Donanım seri numarası, token veya secret loglama.
5. **Lisans & provenance:** Ticari kullanım hakkı doğrulanmamış modeller `research-only` olarak işaretlenir ve commercial export engellenir. Sentetik karakter etiketi ve provenance korunur.
6. **Belge güncellemesi:** Her anlamlı aşamada `docs/STATUS.md`, `docs/DECISIONS.md` ve `docs/BENCHMARKS.md` gerçek verilerle güncellenir.
