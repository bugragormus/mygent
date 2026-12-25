"""Deterministic unit tests for Phase 6.6B Audio & Voice Studio (M3-M11)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from studio.adapters.mock import MockAdapter
from studio.api.app import create_app
from studio.audio.segmenter import segment_text
from studio.config import Settings

TOKEN = "audio-test-token"
H = {"Authorization": f"Bearer {TOKEN}"}


def _cfg(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        cache_dir=tmp_path / "cache",
        session_token=TOKEN,
        worker_mode="mock",
        agent_mode="manual",
        min_free_disk_gb=0.0,
    )


def test_turkish_and_decimal_segmentation() -> None:
    text = (
        "Dr. Ahmet Yılmaz bugün ₺1.250,00 fiyatla el yapımı seramik kupa tanıttı. "
        "Sabah kahveniz için ideal! 25 Aralık 2026 tarihine kadar geçerli.\n\n"
        "İkinci paragraf burada başlıyor. Çiğdem ve Şükrü çok beğendi."
    )
    segs = segment_text(text, max_chars=120)
    assert len(segs) >= 2
    joined = " ".join(segs)
    assert "₺1.250,00" in joined
    assert "Çiğdem" in joined
    assert "Şükrü" in joined


def test_audio_models_and_voice_profile_crud_versioning(tmp_path: Path) -> None:
    app = create_app(_cfg(tmp_path), adapter=MockAdapter())
    with TestClient(app) as c:
        models = c.get("/audio/models", headers=H)
        assert models.status_code == 200
        ids = {m["id"] for m in models.json()}
        assert ids == {"kokoro-82m-bf16", "chatterbox-mtl-v3"}

        # Default seeded voices include TR Chatterbox & EN Kokoro
        voices = c.get("/voices", headers=H).json()
        assert len(voices) >= 4
        assert any(v["language"] == "tr" for v in voices)

        # Reference voice without consent MUST be rejected (400 CONSENT_REQUIRED)
        bad_ref = c.post(
            "/voices",
            headers=H,
            json={"name": "Unconsented", "voice_type": "reference", "consent_confirmed": False},
        )
        assert bad_ref.status_code == 400
        assert bad_ref.json()["detail"]["code"] == "CONSENT_REQUIRED"

        # Consented custom profile + version update
        good = c.post(
            "/voices",
            headers=H,
            json={"name": "Brand Narrator TR", "model_id": "chatterbox-mtl-v3", "language": "tr", "consent_confirmed": True},
        )
        assert good.status_code == 201
        pid = good.json()["id"]
        upd = c.put(f"/voices/{pid}", headers=H, json={"name": "Brand Narrator TR v2", "change_note": "renamed"})
        assert upd.status_code == 200
        assert upd.json()["version"] == 2
        vers = c.get(f"/voices/{pid}/versions", headers=H).json()
        assert len(vers) == 2

        # Kokoro must reject Turkish explicitly
        bad_lang = c.post(
            "/audio/generate",
            headers=H,
            json={"text": "Merhaba dünya", "model_id": "kokoro-82m-bf16", "language": "tr"},
        )
        assert bad_lang.status_code == 400
        assert bad_lang.json()["detail"]["code"] == "UNSUPPORTED_LANGUAGE"

        # Empty script rejected
        empty = c.post("/audio/generate", headers=H, json={"text": "   "})
        assert empty.status_code == 400
