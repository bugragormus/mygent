"""M1 — Shared internal audio execution service reused by API, Agents, and GraphExecutor.

All AI synthesis executes exclusively through the global Scheduler.acquire_heavy_slot().
Never makes loopback HTTP requests back to the FastAPI server.
"""

from __future__ import annotations

import hashlib
import threading
from pathlib import Path
from typing import Any

from studio.adapters.audio import (
    CHATTERBOX_MODEL_ID,
    KOKORO_MODEL_ID,
    ChatterboxMultilingualAdapter,
    KokoroAdapter,
)
from studio.audio.processor import (
    concatenate_audio,
    convert_audio,
    normalize_audio,
    probe_audio,
)
from studio.audio.segmenter import segment_text
from studio.domain.models import new_id
from studio.scheduler.runner import Scheduler
from studio.storage.assets import safe_resolve
from studio.storage.repository import Repository


class AudioExecutionService:
    """Single source of truth for TTS, dialogue, normalization, concatenation, and rights-safe export."""

    def __init__(
        self,
        repo: Repository,
        scheduler: Scheduler,
        *,
        kokoro: KokoroAdapter | None = None,
        chatterbox: ChatterboxMultilingualAdapter | None = None,
    ) -> None:
        self.repo = repo
        self.scheduler = scheduler
        self.kokoro = kokoro or KokoroAdapter()
        self.chatterbox = chatterbox or ChatterboxMultilingualAdapter()

    def resolve_voice_profile(
        self,
        *,
        voice_profile_id: str | None = None,
        character_id: str | None = None,
        language: str | None = None,
        require_commercial: bool = False,
    ) -> dict[str, Any] | None:
        prof = self.repo.audio.get_voice_profile(voice_profile_id) if voice_profile_id else None
        if prof is None and character_id:
            prof = self.repo.audio.get_character_voice(character_id, language=language)
        if prof is not None and require_commercial and not prof.get("commercial_allowed", False):
            raise PermissionError(f"Voice profile '{prof['id']}' is not permitted for commercial use.")
        return prof

    def _acquire_if_needed(self, cancel_event: threading.Event | None, owner: str, *, hold_scheduler: bool):
        if hold_scheduler:
            return self.scheduler.acquire_heavy_slot(cancel_event, owner=owner)
        from contextlib import nullcontext

        return nullcontext()

    def synthesize_tts(
        self,
        text: str,
        *,
        voice_profile_id: str | None = None,
        model_id: str | None = None,
        language: str | None = None,
        preset_voice: str | None = None,
        character_id: str | None = None,
        project_id: str | None = None,
        speed: float = 1.0,
        exaggeration: float = 0.3,
        cfg_weight: float = 0.5,
        temperature: float = 0.8,
        normalize: bool = True,
        target_sample_rate: int = 24000,
        workflow_run_id: str | None = None,
        cancel_event: threading.Event | None = None,
        hold_scheduler: bool = True,
    ) -> dict[str, Any]:
        cleaned = text.strip()
        if not cleaned:
            raise ValueError("Script text cannot be empty.")

        prof = self.resolve_voice_profile(
            voice_profile_id=voice_profile_id,
            character_id=character_id,
            language=language,
        )
        resolved_model = model_id or (prof["model_id"] if prof else KOKORO_MODEL_ID)
        resolved_lang = language or (prof["language"] if prof else ("tr" if resolved_model == CHATTERBOX_MODEL_ID else "en"))
        if resolved_model == KOKORO_MODEL_ID and resolved_lang == "tr":
            raise ValueError("Kokoro does not support Turkish natively. Select Chatterbox Multilingual V3.")

        aid = new_id()
        raw_rel = f"audio/{aid}_raw.wav"
        raw_path = safe_resolve(self.scheduler.settings.assets_dir, raw_rel)
        raw_path.parent.mkdir(parents=True, exist_ok=True)
        final_rel = f"audio/{aid}.wav"
        final_path = safe_resolve(self.scheduler.settings.assets_dir, final_rel)

        ref_path = None
        if prof and prof.get("reference_audio_path"):
            ref_path = safe_resolve(self.scheduler.settings.assets_dir, prof["reference_audio_path"])

        with self._acquire_if_needed(cancel_event, f"audio:{resolved_model}", hold_scheduler=hold_scheduler):
            if resolved_model == KOKORO_MODEL_ID:
                voice = preset_voice or (prof["preset_voice"] if prof else None) or "af_heart"
                res = self.kokoro.synthesize(
                    cleaned,
                    raw_path,
                    voice=voice,
                    speed=speed,
                    lang_code="b" if resolved_lang.startswith("en-gb") else "a",
                    cancel_event=cancel_event,
                )
            else:
                res = self.chatterbox.synthesize(
                    cleaned,
                    raw_path,
                    lang_code=resolved_lang,
                    exaggeration=exaggeration,
                    cfg_weight=cfg_weight,
                    temperature=temperature,
                    ref_audio=ref_path,
                    cancel_event=cancel_event,
                )

        if normalize:
            normalize_audio(raw_path, final_path, target_sample_rate=target_sample_rate)
            raw_path.unlink(missing_ok=True)
        else:
            raw_path.rename(final_path)

        info = probe_audio(final_path)
        raw_bytes = final_path.read_bytes()
        comm = "allowed" if (prof is None or prof.get("commercial_allowed", True)) else "restricted"
        return self.repo.audio.create_audio_asset(
            {
                "id": aid,
                "project_id": project_id or (prof["project_id"] if prof else None),
                "character_id": character_id or (prof["character_id"] if prof else None),
                "voice_profile_id": prof["id"] if prof else None,
                "voice_profile_version": prof["version"] if prof else None,
                "parent_ids": [],
                "relative_path": final_rel,
                "sha256": hashlib.sha256(raw_bytes).hexdigest(),
                "byte_size": len(raw_bytes),
                "duration_s": info["duration_s"],
                "sample_rate": info["sample_rate"],
                "channels": info["channels"],
                "format": "wav",
                "script_text": cleaned,
                "normalized_text": None,
                "language": resolved_lang,
                "model_id": res.model_id,
                "model_revision": res.model_revision,
                "params": {
                    "segments": len(segment_text(cleaned)),
                    "normalized": normalize,
                    "target_sample_rate": target_sample_rate,
                    "speed": speed,
                    "exaggeration": exaggeration,
                    "cfg_weight": cfg_weight,
                    "temperature": temperature,
                    "preset_voice": preset_voice or (prof["preset_voice"] if prof else None),
                },
                "inference_s": res.inference_s,
                "rtf": res.rtf,
                "synthetic_label": True,
                "commercial_status": comm,
                "approved": False,
                "workflow_run_id": workflow_run_id,
            }
        )

    def normalize_asset(
        self,
        asset_id: str,
        *,
        target_lufs: float = -16.0,
        target_sample_rate: int = 24000,
        fade_in_s: float = 0.0,
        fade_out_s: float = 0.0,
        workflow_run_id: str | None = None,
    ) -> dict[str, Any]:
        src = self.repo.audio.get_audio_asset(asset_id)
        if not src:
            raise ValueError(f"Audio asset '{asset_id}' not found")
        src_path = safe_resolve(self.scheduler.settings.assets_dir, src["relative_path"])
        aid = new_id()
        out_rel = f"audio/{aid}.wav"
        out_path = safe_resolve(self.scheduler.settings.assets_dir, out_rel)
        normalize_audio(
            src_path,
            out_path,
            target_lufs=target_lufs,
            target_sample_rate=target_sample_rate,
            fade_in_s=fade_in_s,
            fade_out_s=fade_out_s,
        )
        info = probe_audio(out_path)
        raw_bytes = out_path.read_bytes()
        return self.repo.audio.create_audio_asset(
            {
                "id": aid,
                "project_id": src["project_id"],
                "character_id": src["character_id"],
                "voice_profile_id": src["voice_profile_id"],
                "voice_profile_version": src["voice_profile_version"],
                "parent_ids": [src["id"]],
                "relative_path": out_rel,
                "sha256": hashlib.sha256(raw_bytes).hexdigest(),
                "byte_size": len(raw_bytes),
                "duration_s": info["duration_s"],
                "sample_rate": info["sample_rate"],
                "channels": info["channels"],
                "format": "wav",
                "script_text": src["script_text"],
                "language": src["language"],
                "model_id": "ffmpeg-loudnorm",
                "model_revision": "ffmpeg-9.1",
                "params": {"target_lufs": target_lufs, "target_sample_rate": target_sample_rate},
                "synthetic_label": src["synthetic_label"],
                "commercial_status": src["commercial_status"],
                "approved": False,
                "workflow_run_id": workflow_run_id,
            }
        )

    def concatenate_assets(
        self,
        asset_ids: list[str],
        *,
        pause_s: float = 0.25,
        target_sample_rate: int = 24000,
        project_id: str | None = None,
        workflow_run_id: str | None = None,
    ) -> dict[str, Any]:
        if not asset_ids:
            raise ValueError("Cannot concatenate empty audio asset list")
        sources = []
        paths: list[Path] = []
        comm = "allowed"
        for aid in asset_ids:
            a = self.repo.audio.get_audio_asset(aid)
            if not a:
                raise ValueError(f"Audio asset '{aid}' not found")
            if a["commercial_status"] != "allowed":
                comm = "restricted"
            sources.append(a)
            paths.append(safe_resolve(self.scheduler.settings.assets_dir, a["relative_path"]))

        new_aid = new_id()
        out_rel = f"audio/{new_aid}.wav"
        out_path = safe_resolve(self.scheduler.settings.assets_dir, out_rel)
        concatenate_audio(paths, out_path, pause_s=pause_s, sample_rate=target_sample_rate)
        info = probe_audio(out_path)
        raw_bytes = out_path.read_bytes()
        return self.repo.audio.create_audio_asset(
            {
                "id": new_aid,
                "project_id": project_id or sources[0]["project_id"],
                "parent_ids": asset_ids,
                "relative_path": out_rel,
                "sha256": hashlib.sha256(raw_bytes).hexdigest(),
                "byte_size": len(raw_bytes),
                "duration_s": info["duration_s"],
                "sample_rate": info["sample_rate"],
                "channels": info["channels"],
                "format": "wav",
                "script_text": "\n".join(s["script_text"] for s in sources),
                "language": sources[0]["language"],
                "model_id": "ffmpeg-concat",
                "model_revision": "ffmpeg-9.1",
                "params": {"pause_s": pause_s, "segment_ids": asset_ids},
                "synthetic_label": True,
                "commercial_status": comm,
                "approved": False,
                "workflow_run_id": workflow_run_id,
            }
        )

    def synthesize_dialogue(
        self,
        segments: list[dict[str, Any]],
        *,
        pause_s: float = 0.30,
        normalize: bool = True,
        target_sample_rate: int = 24000,
        project_id: str | None = None,
        workflow_run_id: str | None = None,
        cancel_event: threading.Event | None = None,
    ) -> dict[str, Any]:
        if not segments:
            raise ValueError("Dialogue segments cannot be empty")
        seg_ids: list[str] = []
        with self.scheduler.acquire_heavy_slot(cancel_event, owner="audio:dialogue"):
            for seg in segments:
                txt = str(seg.get("text", "")).strip()
                spk = str(seg.get("speaker", "Speaker"))
                vpid = seg.get("voice_profile_id")
                lang = seg.get("language")
                rec = self.synthesize_tts(
                    txt,
                    voice_profile_id=vpid,
                    language=lang,
                    project_id=project_id,
                    normalize=False,
                    target_sample_rate=target_sample_rate,
                    workflow_run_id=workflow_run_id,
                    cancel_event=cancel_event,
                    hold_scheduler=False,
                )
                seg_ids.append(rec["id"])
        assembled = self.concatenate_assets(
            seg_ids,
            pause_s=pause_s,
            target_sample_rate=target_sample_rate,
            project_id=project_id,
            workflow_run_id=workflow_run_id,
        )
        if normalize:
            assembled = self.normalize_asset(
                assembled["id"],
                target_sample_rate=target_sample_rate,
                workflow_run_id=workflow_run_id,
            )
        return {"assembled": assembled, "segment_ids": seg_ids}

    def export_asset(
        self,
        asset_id: str,
        *,
        fmt: str = "mp3",
        mode: str = "internal",
    ) -> dict[str, Any]:
        a = self.repo.audio.get_audio_asset(asset_id)
        if not a:
            raise ValueError(f"Audio asset '{asset_id}' not found")
        if mode == "commercial" and a["commercial_status"] != "allowed":
            raise PermissionError(f"COMMERCIAL_EXPORT_BLOCKED: asset '{asset_id}' has commercial_status='{a['commercial_status']}'")
        src = safe_resolve(self.scheduler.settings.assets_dir, a["relative_path"])
        if a["format"] == fmt:
            info = probe_audio(src)
            return {"asset_id": asset_id, "format": fmt, "mode": mode, "path": str(src), **info}
        out_rel = f"audio/exports/{asset_id}.{fmt}"
        out_path = safe_resolve(self.scheduler.settings.assets_dir, out_rel)
        convert_audio(src, out_path, fmt=fmt)
        info = probe_audio(out_path)
        return {"asset_id": asset_id, "format": fmt, "mode": mode, "path": str(out_path), **info}
