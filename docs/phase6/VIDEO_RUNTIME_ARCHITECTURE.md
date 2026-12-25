# Phase 6.5A — Isolated Video Runtime Architecture (`M4`)

To protect the working `mflux 0.25.0`, `mlx-lm 0.32.2`, `mlx-vlm 0.8.6`, and `llama.cpp 1.1.1` environments:

1. **Dedicated isolated venv:** `video-env/` managed via `uv` with pinned `mlx`, `mlx-video` (or `wan2.1` script deps), `safetensors`, and `huggingface_hub` — **zero changes** to `backend/.venv` or `~/.local/share/uv/tools/mflux/`.
2. **Adapter SDK integration:** New `VideoAdapter` registered in `backend/src/studio/adapters/sdk.py` reporting live installation, capabilities (`text-to-video` / `image-to-video`), timeout, and cancel support via `GET /hub/runtimes`.
3. **Global Scheduler Exclusivity:** All video jobs execute strictly inside `Scheduler.acquire_heavy_slot(cancel_event, owner="video:...")` — never concurrently with image generation, editing, VLM, PhotoAgent, or SeedVR2.
4. **Asset Persistence & FFmpeg Assembly:** Output MP4/MOV registered under `assets/videos/{id}.mp4` with SHA-256, `parent_ids` (for I2V source image!), `model_id`, `model_revision`, `fps`, `frame_count`, `duration_s`, `commercial_status` inheritance, and `approved=False`.
5. **Strict Offline & Pinned Safety:** No cloud fallback, no silent unpinned downloads, subprocess cancellation with SIGTERM→SIGKILL and partial file cleanup.
