"""Phase 6.6C closure regression tests (M1 24/48kHz loudnorm, M3 deps/char voice, M4 rights)."""

from __future__ import annotations

import hashlib
import math
import struct
import wave
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from studio.adapters.mock import MockAdapter
from studio.api.app import create_app
from studio.audio.processor import normalize_audio, probe_audio
from studio.config import Settings

TOKEN = "p66c-test-token"
H = {"Authorization": f"Bearer {TOKEN}"}


def _write_sine_wav(path: Path, *, sr: int = 24000, dur_s: float = 1.0) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    n = int(sr * dur_s)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(n):
            v = int(12000 * math.sin(2.0 * math.pi * 440.0 * i / sr))
            frames.extend(struct.pack("<h", v))
        wf.writeframes(bytes(frames))


def _cfg(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        cache_dir=tmp_path / "cache",
        session_token=TOKEN,
        worker_mode="mock",
        agent_mode="manual",
        min_free_disk_gb=0.0,
    )


def test_m1_loudnorm_preserves_explicit_24k_and_48k_sample_rate(tmp_path: Path) -> None:
    src = tmp_path / "raw_24k.wav"
    _write_sine_wav(src, sr=24000, dur_s=1.0)
    out24 = tmp_path / "norm_24k.wav"
    normalize_audio(src, out24)
    info24 = probe_audio(out24)
    assert info24["sample_rate"] == 24000
    assert info24["channels"] == 1
    assert abs(info24["duration_s"] - 1.0) < 0.05

    out48 = tmp_path / "norm_48k.wav"
    normalize_audio(src, out48, target_sample_rate=48000)
    info48 = probe_audio(out48)
    assert info48["sample_rate"] == 48000
    assert info48["byte_size"] > info24["byte_size"]

    with pytest.raises(ValueError, match="Unsupported output sample rate"):
        normalize_audio(src, tmp_path / "bad.wav", target_sample_rate=192000)


def test_m3_m4_rights_defaults_character_assignment_and_dependency_safe_delete(tmp_path: Path) -> None:
    cfg = _cfg(tmp_path)
    app = create_app(cfg, adapter=MockAdapter())
    with TestClient(app) as c:
        char = c.post("/characters", headers=H, json={"name": "Deniz", "appearance": "synthetic"}).json()

        # M4: custom reference voice without explicit commercial_allowed MUST default to False
        ref_prof = c.post(
            "/voices",
            headers=H,
            json={
                "name": "Deniz Private Ref",
                "model_id": "chatterbox-mtl-v3",
                "language": "tr",
                "voice_type": "reference",
                "character_id": char["id"],
                "consent_confirmed": True,
                "consent_note": "Synthetic authorized test",
            },
        )
        assert ref_prof.status_code == 201, ref_prof.text
        prof = ref_prof.json()
        assert prof["commercial_allowed"] is False

        # M3: character voice lookup returns language-matched profile
        looked_up = app.state.repo.audio.get_character_voice(char["id"], language="tr")
        assert looked_up is not None and looked_up["id"] == prof["id"]

        # Create a restricted audio asset linked to that profile
        wav_path = cfg.assets_dir / "audio" / "restricted.wav"
        _write_sine_wav(wav_path, sr=24000, dur_s=0.5)
        raw = wav_path.read_bytes()
        asset = app.state.repo.audio.create_audio_asset(
            {
                "voice_profile_id": prof["id"],
                "voice_profile_version": prof["version"],
                "character_id": char["id"],
                "relative_path": "audio/restricted.wav",
                "sha256": hashlib.sha256(raw).hexdigest(),
                "byte_size": len(raw),
                "duration_s": 0.5,
                "sample_rate": 24000,
                "channels": 1,
                "format": "wav",
                "script_text": "Test",
                "language": "tr",
                "model_id": "chatterbox-mtl-v3",
                "model_revision": "test",
                "commercial_status": "restricted",
            }
        )

        # M4: commercial export MUST be blocked (403) even when requesting MP3 conversion
        exp = c.post(f"/audio/assets/{asset['id']}/export?fmt=mp3&mode=commercial", headers=H)
        assert exp.status_code == 403

        # M3: deleting a profile referenced by historical assets MUST fail with 409 PROFILE_IN_USE
        d = c.delete(f"/voices/{prof['id']}", headers=H)
        assert d.status_code == 409
        assert d.json()["detail"]["code"] == "PROFILE_IN_USE"
