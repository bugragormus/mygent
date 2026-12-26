"""Deterministic local FFmpeg 9.1 video assembly engine (Option C — Phase 6.5B).

All subprocess calls use shell=False with explicit allowlisted arguments,
cancellable process termination, atomic temp-to-final publication, and FFprobe verification.
Does NOT perform generative video inference.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

ASPECT_RESOLUTIONS: dict[str, dict[str, tuple[int, int]]] = {
    "9:16": {"720p": (720, 1280), "1080p": (1080, 1920)},
    "1:1": {"720p": (720, 720), "1080p": (1080, 1080)},
    "16:9": {"720p": (1280, 720), "1080p": (1920, 1080)},
}


class VideoAssemblyError(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class VideoAssemblyCancelled(VideoAssemblyError):
    def __init__(self) -> None:
        super().__init__("CANCELLED", "Video assembly cancelled by user.")


def _ffmpeg_bin() -> str:
    from studio.adapters.sdk import _find_binary

    p = _find_binary("ffmpeg")
    if not p:
        raise VideoAssemblyError("FFMPEG_MISSING", "ffmpeg executable not found.")
    return p


def _ffprobe_bin() -> str:
    from studio.adapters.sdk import _find_binary

    p = _find_binary("ffprobe")
    if not p:
        raise VideoAssemblyError("FFPROBE_MISSING", "ffprobe executable not found.")
    return p


def _run_cancellable(cmd: list[str], *, cancel_event: threading.Event | None = None, timeout_s: int = 300) -> str:
    proc = subprocess.Popen(cmd, shell=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    deadline = time.monotonic() + timeout_s
    try:
        while proc.poll() is None:
            if cancel_event and cancel_event.is_set():
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)
                raise VideoAssemblyCancelled()
            if time.monotonic() > deadline:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                raise VideoAssemblyError("TIMEOUT", f"FFmpeg exceeded {timeout_s}s.")
            time.sleep(0.15)
        stdout, stderr = proc.communicate(timeout=5)
    except Exception:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)
        raise
    if proc.returncode != 0:
        raise VideoAssemblyError("FFMPEG_FAILED", (stderr or stdout)[-600:])
    return stdout or ""


def resolve_dimensions(aspect: str = "9:16", quality: str = "1080p") -> tuple[int, int]:
    if aspect not in ASPECT_RESOLUTIONS:
        raise VideoAssemblyError("INVALID_ASPECT", f"Unsupported aspect ratio '{aspect}'.")
    if quality not in ASPECT_RESOLUTIONS[aspect]:
        raise VideoAssemblyError("INVALID_QUALITY", f"Unsupported quality '{quality}'.")
    return ASPECT_RESOLUTIONS[aspect][quality]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(blk)
    return h.hexdigest()


def probe_video(path: Path) -> dict[str, Any]:
    out = subprocess.check_output(
        [
            _ffprobe_bin(),
            "-v", "error",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            str(path),
        ],
        shell=False,
        text=True,
    )
    data = json.loads(out)
    vstream = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
    astream = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
    fmt = data.get("format", {})
    fr = vstream.get("r_frame_rate", "30/1")
    num, den = (fr.split("/") + ["1"])[:2]
    fps = round(float(num) / max(float(den), 1.0), 2)
    return {
        "width": int(vstream.get("width", 0)),
        "height": int(vstream.get("height", 0)),
        "duration_s": round(float(fmt.get("duration", 0.0)), 3),
        "fps": fps,
        "video_codec": vstream.get("codec_name", ""),
        "audio_codec": astream.get("codec_name") if astream else None,
        "audio_sample_rate": int(astream.get("sample_rate", 0)) if astream else None,
        "byte_size": path.stat().st_size,
        "sha256": sha256_file(path),
    }


def write_srt(segments: list[dict[str, Any]], out_path: Path) -> Path:
    """Write UTF-8 SRT file preserving Turkish characters (çğıİöşü)."""
    def _fmt_ts(sec: float) -> str:
        ms = max(0, int(round(sec * 1000)))
        h, rem = divmod(ms, 3_600_000)
        m, rem = divmod(rem, 60_000)
        s, ms_rem = divmod(rem, 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms_rem:03d}"

    blocks = []
    for idx, seg in enumerate(segments, 1):
        start = float(seg.get("start_s", 0.0))
        end = max(start + 0.2, float(seg.get("end_s", start + 2.0)))
        text = str(seg.get("text", "")).strip()
        if text:
            blocks.append(f"{idx}\n{_fmt_ts(start)} --> {_fmt_ts(end)}\n{text}\n")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(blocks), encoding="utf-8")
    return out_path


def render_ken_burns_clip(
    image_path: Path,
    out_path: Path,
    *,
    duration_s: float = 5.0,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    motion: str = "zoom_in",
    cancel_event: threading.Event | None = None,
) -> Path:
    """Render one still image into an H.264 MP4 clip with smooth, jitter-free Ken Burns pan/zoom.

    Supersamples 2x before FFmpeg's `zoompan` filter to avoid integer pixel-rounding shake,
    then downscales cleanly with lanczos to the target output dimensions.
    """
    frames = max(1, int(round(duration_s * fps)))
    ss_w, ss_h = width * 2, height * 2
    if motion == "zoom_out":
        zp = f"zoompan=z='if(lte(on,1),1.10,max(1.0,zoom-0.10/{frames}))':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={ss_w}x{ss_h}:fps={fps}"
    elif motion == "pan_right":
        zp = f"zoompan=z='1.08':x='(iw-iw/zoom)*on/{frames}':y='ih/2-(ih/zoom/2)':d={frames}:s={ss_w}x{ss_h}:fps={fps}"
    elif motion == "static":
        zp = f"zoompan=z='1.0':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={ss_w}x{ss_h}:fps={fps}"
    else:  # zoom_in
        zp = f"zoompan=z='min(zoom+0.10/{frames},1.10)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={ss_w}x{ss_h}:fps={fps}"

    vf = (
        f"scale={ss_w}:{ss_h}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={ss_w}:{ss_h},{zp},"
        f"scale={width}:{height}:flags=lanczos,format=yuv420p"
    )
    tmp = out_path.with_suffix(".tmp.mp4")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    import os
    import sys
    default_enc = "h264_videotoolbox" if sys.platform == "darwin" else "libx264"
    preferred_enc = os.environ.get("MYGENT_VIDEO_ENCODER", default_enc)
    enc_args = (
        ["-c:v", "h264_videotoolbox", "-b:v", "6M"]
        if preferred_enc == "h264_videotoolbox"
        else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "22"]
    )
    cmd = [
        _ffmpeg_bin(), "-y",
        "-loop", "1",
        "-i", str(image_path),
        "-vf", vf,
        "-t", f"{duration_s:.3f}",
        *enc_args,
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        str(tmp),
    ]
    try:
        _run_cancellable(cmd, cancel_event=cancel_event)
        tmp.rename(out_path)
    finally:
        tmp.unlink(missing_ok=True)
    return out_path


def extract_thumbnail(video_path: Path, out_path: Path, *, at_s: float = 0.5) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        _ffmpeg_bin(), "-y",
        "-ss", f"{at_s:.2f}",
        "-i", str(video_path),
        "-frames:v", "1",
        "-q:v", "2",
        str(out_path),
    ]
    _run_cancellable(cmd)
    return out_path


def assemble_video_project(
    scenes: list[dict[str, Any]],
    out_path: Path,
    *,
    aspect: str = "9:16",
    quality: str = "1080p",
    fps: int = 30,
    voiceover_path: Path | None = None,
    voiceover_volume: float = 1.0,
    bgm_path: Path | None = None,
    bgm_volume: float = 0.18,
    subtitles: list[dict[str, Any]] | None = None,
    cancel_event: threading.Event | None = None,
) -> dict[str, Any]:
    """Assemble multi-scene images -> MP4 with Ken Burns motion, optional VO/BGM mix, and UTF-8 SRT mov_text subtitles."""
    if not scenes:
        raise VideoAssemblyError("EMPTY_SCENES", "At least one scene is required.")
    width, height = resolve_dimensions(aspect, quality)
    work_dir = out_path.parent / f".work_{out_path.stem}"
    work_dir.mkdir(parents=True, exist_ok=True)
    tmp_final = out_path.with_suffix(".tmp.mp4")
    t0 = time.monotonic()
    try:
        # 1. Render each scene clip
        clips: list[Path] = []
        total_dur = 0.0
        for idx, sc in enumerate(scenes):
            img = Path(str(sc["image_path"]))
            if not img.exists():
                raise VideoAssemblyError("SCENE_IMAGE_MISSING", f"Scene {idx + 1} image missing: {img}")
            dur = max(0.5, float(sc.get("duration_s", 5.0)))
            motion = str(sc.get("motion", "zoom_in"))
            clip_out = work_dir / f"scene_{idx:02d}.mp4"
            render_ken_burns_clip(img, clip_out, duration_s=dur, width=width, height=height, fps=fps, motion=motion, cancel_event=cancel_event)
            clips.append(clip_out)
            total_dur += dur

        # 2. Concatenate scene clips
        concat_txt = work_dir / "concat.txt"
        concat_txt.write_text("\n".join(f"file '{c.resolve()}'" for c in clips) + "\n", encoding="utf-8")
        joined = work_dir / "joined.mp4"
        _run_cancellable(
            [_ffmpeg_bin(), "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(joined)],
            cancel_event=cancel_event,
        )

        # 3. Mux optional audio (voiceover + BGM) + optional UTF-8 mov_text subtitles
        cmd = [_ffmpeg_bin(), "-y", "-i", str(joined)]
        next_idx = 1
        vo_idx: int | None = None
        bgm_idx: int | None = None
        srt_idx: int | None = None

        if voiceover_path and voiceover_path.exists():
            cmd.extend(["-i", str(voiceover_path)])
            vo_idx = next_idx
            next_idx += 1
        if bgm_path and bgm_path.exists():
            cmd.extend(["-stream_loop", "-1", "-i", str(bgm_path)])
            bgm_idx = next_idx
            next_idx += 1
        if subtitles:
            srt_path = write_srt(subtitles, work_dir / "subtitles.srt")
            cmd.extend(["-i", str(srt_path)])
            srt_idx = next_idx
            next_idx += 1

        if vo_idx is not None and bgm_idx is not None:
            fade_start = max(0.0, total_dur - 1.2)
            fc = (
                f"[{vo_idx}:a]volume={voiceover_volume:.2f},aresample=48000[vo];"
                f"[{bgm_idx}:a]volume={bgm_volume:.2f},aresample=48000,afade=t=out:st={fade_start:.2f}:d=1.2[bgm];"
                f"[vo][bgm]amix=inputs=2:duration=first:dropout_transition=2[aout]"
            )
            cmd.extend(["-filter_complex", fc, "-map", "0:v", "-map", "[aout]"])
        elif vo_idx is not None:
            cmd.extend(["-map", "0:v", "-map", f"{vo_idx}:a", "-af", f"volume={voiceover_volume:.2f},aresample=48000"])
        elif bgm_idx is not None:
            fade_start = max(0.0, total_dur - 1.2)
            cmd.extend(["-map", "0:v", "-map", f"{bgm_idx}:a", "-af", f"volume={bgm_volume:.2f},aresample=48000,afade=t=out:st={fade_start:.2f}:d=1.2"])
        else:
            cmd.extend(["-map", "0:v"])

        if srt_idx is not None:
            cmd.extend(["-map", f"{srt_idx}:s", "-c:s", "mov_text", "-metadata:s:s:0", "language=tur"])

        cmd.extend(["-c:v", "copy"])
        if vo_idx is not None or bgm_idx is not None:
            cmd.extend(["-c:a", "aac", "-b:a", "192k", "-ar", "48000"])
        cmd.extend(["-t", f"{total_dur:.3f}", "-movflags", "+faststart", str(tmp_final)])

        _run_cancellable(cmd, cancel_event=cancel_event)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_final.rename(out_path)
        meta = probe_video(out_path)
        meta["render_s"] = round(time.monotonic() - t0, 2)
        meta["scene_count"] = len(scenes)
        meta["aspect"] = aspect
        meta["quality"] = quality
        meta["has_subtitles"] = srt_idx is not None
        return meta
    finally:
        tmp_final.unlink(missing_ok=True)
        shutil.rmtree(work_dir, ignore_errors=True)
