# Handoff — MyGent (Local AI Creator Studio)

**Updated:** 2026-12-25  
**Phase Status:** **Phase 6.5A.1 (Local Video Feasibility Refresh) COMPLETE** — zero downloads, zero runtime changes. Awaiting owner selection (**Option C / B / D**) before Phase 6.5B.  
**Branch / Remote:** `main` → `https://github.com/bugragormus/mygent.git`

## Phase 6.5A.1 Summary (`45.00 GiB` free / `15.00 GiB` budget above `30 GiB` reserve)
- All checked `apache-2.0` generative video repos exceed the `15 GiB` disk budget (`Wan2.1 1.3B` `26.95 GiB`, `Wan2.2 5B` `31.85 GiB`, `Wan2.2 Q8 MLX` `18.24 GiB`, `Lance 3B BF16` `14.56 GiB` leaves only `0.44 GiB` headroom before env/temp/swap).
- Only small repo (`bahae98/Wan2.2-Fun-5B-InP-Turbo-int4-mlx`, `5.37 GiB`) is third-party unverified with **`license: other`**.
- **Recommended:** **Option C — Deterministic FFmpeg 9.1 Video Assembly (`0 B` download)** combining existing images + Kokoro/Chatterbox voiceovers.
- **Baseline:** 10 installed models · Backend `74 passed, 1 skipped, 1 warning` · Swift `5 passed, 0 failed` · Release app `RELEASE_OK`.
