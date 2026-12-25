# Phase 6.5A — Video Workflow Architecture (`M6`)

## Future Typed Video Nodes (Added Only After Real Inference Succeeds)
- `video_prompt` (`TEXT` → `TEXT`)
- `text_to_video` (`TEXT` → `VIDEO`) — requires `text-to-video` adapter
- `image_to_video` (`IMAGE` + `TEXT` → `VIDEO`) — requires `image-to-video` adapter
- `frame_extract` (`VIDEO` → `IMAGE`) — deterministic via installed `ffmpeg 9.1`
- `video_output` (`VIDEO` → `VIDEO`) — SQLite-validated asset output

## Planned UGC Video Workflow
`Campaign Brief` → `Qwen3 Planner` → `Z-Image Turbo` → `Qwen2.5-VL QA` → `PhotoAgent Aesthetic` → `SeedVR2 3B Upscale` → **`Image-to-Video (Wan 2.2 TI2V 5B Q4)`** → `FFmpeg Frame Extract` → `Human Approval` → `Video Output`

Note: Image-only reviewers (`Qwen2.5-VL`, `PhotoAgent`) inspect extracted keyframes — they must never be advertised as full temporal video understanding models.
