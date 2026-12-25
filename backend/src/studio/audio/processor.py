"""M9 — Deterministic FFmpeg/FFprobe audio processing service (no AI inference)."""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any


def _bin(name: str) -> str:
    from studio.adapters.sdk import _find_binary

    found = _find_binary(name)
    if not found:
        raise RuntimeError(f"Required audio tool '{name}' not found on PATH or MyGent managed bin")
    return found


def probe_audio(path: Path) -> dict[str, Any]:
    """Inspect duration, codec, sample rate, channels, bitrate, and container via ffprobe."""
    if not path.exists():
        raise FileNotFoundError(f"Audio file not found: {path}")
    proc = subprocess.run(
        [
            _bin("ffprobe"),
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(path),
        ],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {proc.stderr[-300:]}")
    data = json.loads(proc.stdout or "{}")
    stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), {})
    fmt = data.get("format", {})
    return {
        "duration_s": round(float(fmt.get("duration") or stream.get("duration") or 0.0), 4),
        "sample_rate": int(stream.get("sample_rate") or 0),
        "channels": int(stream.get("channels") or 0),
        "codec": stream.get("codec_name") or "",
        "container": fmt.get("format_name") or "",
        "bit_rate": int(fmt.get("bit_rate") or stream.get("bit_rate") or 0),
        "byte_size": path.stat().st_size,
    }


def convert_audio(src: Path, dest: Path, *, fmt: str = "mp3", sample_rate: int | None = None, channels: int | None = None) -> Path:
    """Convert audio deterministically to WAV or MP3 via FFmpeg."""
    if fmt not in {"wav", "mp3"}:
        raise ValueError(f"Unsupported output format: {fmt}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [_bin("ffmpeg"), "-y", "-i", str(src)]
    if sample_rate:
        cmd.extend(["-ar", str(int(sample_rate))])
    if channels:
        cmd.extend(["-ac", str(int(channels))])
    if fmt == "mp3":
        cmd.extend(["-codec:a", "libmp3lame", "-q:a", "2"])
    cmd.append(str(dest))
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
    if proc.returncode != 0 or not dest.exists():
        raise RuntimeError(f"ffmpeg convert failed: {proc.stderr[-400:]}")
    return dest


def normalize_audio(
    src: Path,
    dest: Path,
    *,
    target_lufs: float = -16.0,
    target_sample_rate: int | None = None,
    fade_in_s: float = 0.0,
    fade_out_s: float = 0.0,
) -> Path:
    """Apply EBU R128 loudness normalization preserving an explicit output sample rate.

    FFmpeg's loudnorm filter internally upsamples to 192 kHz; always pass `-ar`
    so normalized outputs remain at the native model rate (e.g. 24 kHz) or an
    explicitly requested production rate (e.g. 48 kHz).
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    info = probe_audio(src)
    out_sr = int(target_sample_rate) if target_sample_rate is not None else int(info["sample_rate"] or 24000)
    if out_sr not in {16000, 22050, 24000, 44100, 48000}:
        raise ValueError(f"Unsupported output sample rate: {out_sr}")
    filters = [f"loudnorm=I={target_lufs:.1f}:TP=-1.5:LRA=11"]
    if fade_in_s > 0:
        filters.append(f"afade=t=in:st=0:d={fade_in_s:.2f}")
    if fade_out_s > 0:
        st = max(0.0, info["duration_s"] - fade_out_s)
        filters.append(f"afade=t=out:st={st:.2f}:d={fade_out_s:.2f}")
    proc = subprocess.run(
        [
            _bin("ffmpeg"), "-y", "-i", str(src),
            "-af", ",".join(filters),
            "-ar", str(out_sr),
            "-ac", str(int(info["channels"] or 1)),
            str(dest),
        ],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if proc.returncode != 0 or not dest.exists():
        raise RuntimeError(f"ffmpeg normalize failed: {proc.stderr[-400:]}")
    return dest


def concatenate_audio(inputs: list[Path], dest: Path, *, pause_s: float = 0.25, sample_rate: int = 24000) -> Path:
    """Concatenate ordered audio segments with an optional deterministic silence pause."""
    if not inputs:
        raise ValueError("Cannot concatenate empty audio segment list")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="mygent_concat_") as tmp:
        tmp_dir = Path(tmp)
        norm_inputs: list[Path] = []
        for idx, p in enumerate(inputs):
            np_out = tmp_dir / f"seg_{idx:03d}.wav"
            convert_audio(p, np_out, fmt="wav", sample_rate=sample_rate, channels=1)
            norm_inputs.append(np_out)

        silence_path = None
        if pause_s > 0 and len(norm_inputs) > 1:
            silence_path = tmp_dir / "silence.wav"
            proc = subprocess.run(
                [
                    _bin("ffmpeg"),
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    f"anullsrc=r={sample_rate}:cl=mono",
                    "-t",
                    f"{pause_s:.3f}",
                    str(silence_path),
                ],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            if proc.returncode != 0:
                raise RuntimeError(f"ffmpeg silence failed: {proc.stderr[-300:]}")

        list_file = tmp_dir / "concat.txt"
        lines: list[str] = []
        for idx, p in enumerate(norm_inputs):
            lines.append(f"file '{p}'")
            if silence_path and idx < len(norm_inputs) - 1:
                lines.append(f"file '{silence_path}'")
        list_file.write_text("\n".join(lines) + "\n")

        proc = subprocess.run(
            [_bin("ffmpeg"), "-y", "-f", "concat", "-safe", "0", "-i", str(list_file), "-c:a", "pcm_s16le", str(dest)],
            capture_output=True,
            text=True,
            timeout=90,
            check=False,
        )
        if proc.returncode != 0 or not dest.exists():
            raise RuntimeError(f"ffmpeg concat failed: {proc.stderr[-400:]}")
    return dest
