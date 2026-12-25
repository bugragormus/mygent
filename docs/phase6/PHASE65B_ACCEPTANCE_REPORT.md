# Phase 6.5B — Deterministic Video Assembly & Native Video Studio Acceptance Report

## Result: **PASS (Option C — FFmpeg 9.1, Zero Downloads)**

### Real Multi-Format 1080p Exports (`30fps`, `h264/aac`, Real `Mila` Scenes + Real Chatterbox TR VO + UTF-8 Turkish SRT)
Evidence: [phase65b_video_verify.json](file:///Users/bugragormus/Desktop/business/mygent/docs/phase6/evidence/phase65b_video_verify.json)

| Format | Resolution | Duration | Video / Audio Codec | Render Time | File Size |
|---|---|---:|---|---:|---:|
| **`9:16` Vertical** | `1080×1920` | `15.0s` | `h264` / `aac 48 kHz` | **`1.28s`** | `1,622,187 B` |
| **`1:1` Square** | `1080×1080` | `15.0s` | `h264` / `aac 48 kHz` | **`1.28s`** | `1,226,381 B` |
| **`16:9` Landscape** | `1920×1080` | `15.0s` | `h264` / `aac 48 kHz` | **`1.27s`** | `1,590,508 B` |

- **Real cancellation:** `cancelled=True`, `leftover_files=0`.
- **Commercial rights inheritance:** Restricted source image asset (`chatr-omni-2.1-mlx-4bit`) forces rendered MP4 `commercial_allowed=False` → internal export `200`, commercial export **`403`** (`test_phase65b_video.py`).
- **Native UI:** [VideoStudioView.swift](file:///Users/bugragormus/Desktop/business/mygent/desktop/Sources/CreatorStudioApp/Features/VideoStudioView.swift) integrated into sidebar with `AVKit` `VideoPlayer`, Graphite Black & Electric Violet design system, TR/EN strings, and explicit `DETERMINISTIC` badge (never labeled generative video).
- **Local owner review pack (gitignored):** `outputs/phase65b/owner-review/index.html` (`OWNER_REVIEW_REQUIRED`).
- **Deferred:** Generative video inference & lip-sync remain deferred; zero model downloads performed.
