"""Phase 6.5B real FFmpeg 9.1 verification:
1. Real 15s vertical (9:16, 1080x1920) 3-scene Mila ad with Ken Burns zoom_in/pan_right/zoom_out,
   real Chatterbox TR voiceover, and UTF-8 Turkish SRT subtitles (çğıİöşü).
2. Square (1:1, 1080x1080) and landscape (16:9, 1920x1080) exports.
3. Thumbnail extraction & real FFprobe metadata checks.
4. Real cancellation test (terminate mid-render, confirm temp cleanup).
5. Writes local HTML owner review pack & sanitized JSON evidence.
"""

from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend" / "src"))

from studio.video.assembler import (
    VideoAssemblyCancelled,
    assemble_video_project,
    extract_thumbnail,
)

BASE = ROOT / "outputs" / "phase65b"
REV = BASE / "owner-review"
EV_PATH = ROOT / "docs" / "phase6" / "evidence" / "phase65b_video_verify.json"


def main() -> None:
    BASE.mkdir(parents=True, exist_ok=True)
    REV.mkdir(parents=True, exist_ok=True)
    EV_PATH.parent.mkdir(parents=True, exist_ok=True)

    img1 = ROOT / "outputs" / "phase67e" / "benchmark" / "s8_product_mug_single_ref.png"
    img2 = ROOT / "outputs" / "phase67e" / "benchmark" / "s4_casual_summer_single_ref.png"
    img3 = ROOT / "outputs" / "phase67e" / "benchmark" / "s1_studio_shirt_single_ref.png"
    vo = ROOT / "outputs" / "audio-verification" / "dialogue_2speaker_tr_24k.wav"

    scenes = [
        {"image_path": str(img1), "duration_s": 5.0, "motion": "zoom_in"},
        {"image_path": str(img2), "duration_s": 5.0, "motion": "pan_right"},
        {"image_path": str(img3), "duration_s": 5.0, "motion": "zoom_out"},
    ]
    subtitles = [
        {"start_s": 0.2, "end_s": 4.8, "text": "Güne sıcak bir başlangıç için mat seramik kahve kupası."},
        {"start_s": 5.2, "end_s": 9.8, "text": "Doğal ışık, zarif tasarım ve özgün stil bir arada."},
        {"start_s": 10.2, "end_s": 14.8, "text": "MyGent Stüdyo — tamamen yerel içerik üretimi."},
    ]

    results = {}
    for label, aspect, quality in [
        ("mila_ad_9x16_1080p", "9:16", "1080p"),
        ("mila_ad_1x1_1080p", "1:1", "1080p"),
        ("mila_ad_16x9_1080p", "16:9", "1080p"),
    ]:
        outp = BASE / f"{label}.mp4"
        print(f"=== Rendering {label} ({aspect} {quality}) ===", flush=True)
        meta = assemble_video_project(
            scenes, outp, aspect=aspect, quality=quality, fps=30,
            voiceover_path=vo, subtitles=subtitles,
        )
        results[label] = meta
        print(f"  OK: {meta['width']}x{meta['height']} dur={meta['duration_s']}s codec={meta['video_codec']}/{meta['audio_codec']} render={meta['render_s']}s size={meta['byte_size']}", flush=True)

    thumb = extract_thumbnail(BASE / "mila_ad_9x16_1080p.mp4", BASE / "mila_ad_thumb.jpg", at_s=1.5)

    # Real cancellation test
    cancel_evt = threading.Event()
    def _trip() -> None:
        time.sleep(0.4)
        cancel_evt.set()
    threading.Thread(target=_trip, daemon=True).start()
    cancel_ok = False
    try:
        assemble_video_project(
            [{"image_path": str(img1), "duration_s": 25.0, "motion": "zoom_in"}],
            BASE / "should_cancel.mp4",
            aspect="9:16",
            quality="1080p",
            cancel_event=cancel_evt,
        )
    except VideoAssemblyCancelled:
        cancel_ok = True
    tmp_left = list(BASE.glob("should_cancel*.mp4"))
    print(f"=== Cancellation test: cancelled={cancel_ok} leftover_files={len(tmp_left)} ===", flush=True)

    ev = {
        "phase": "6.5B",
        "mode": "deterministic_ffmpeg_9.1_option_c",
        "generative_video": False,
        "renders": results,
        "thumbnail_bytes": thumb.stat().st_size,
        "cancellation_verified": cancel_ok and not tmp_left,
        "owner_visual_listening_acceptance": "OWNER_REVIEW_REQUIRED",
    }
    EV_PATH.write_text(json.dumps(ev, indent=2), encoding="utf-8")

    html = (
        "<!doctype html><html><body style='background:#0d0d12;color:#eee;font-family:system-ui;padding:24px'>"
        "<h1>Mila — Phase 6.5B Deterministic Video Review Pack (FFmpeg 9.1)</h1>"
        "<p style='color:#f59e0b'>Status: OWNER_REVIEW_REQUIRED · Deterministic Ken Burns + Chatterbox TR VO + UTF-8 SRT subtitles (NOT generative video).</p>"
        "<div style='display:flex;gap:20px;flex-wrap:wrap;align-items:flex-start'>"
        "<div><h3>9:16 Vertical (1080×1920)</h3><video controls width='270' src='../mila_ad_9x16_1080p.mp4'></video></div>"
        "<div><h3>1:1 Square (1080×1080)</h3><video controls width='360' src='../mila_ad_1x1_1080p.mp4'></video></div>"
        "<div><h3>16:9 Landscape (1920×1080)</h3><video controls width='480' src='../mila_ad_16x9_1080p.mp4'></video></div>"
        "</div></body></html>"
    )
    (REV / "index.html").write_text(html, encoding="utf-8")
    print(f"=== Wrote {EV_PATH} & {REV / 'index.html'} ===", flush=True)


if __name__ == "__main__":
    main()
