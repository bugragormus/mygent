# Phase 6.5A — Video Remaining Issues & Limitations

1. **No video weights downloaded yet:** Phase 6.5A is strictly research, architecture, and existing image-engine verification.
2. **Exact quantized MLX file sizes:** Final byte sizes and SHA-256 LFS OIDs for converted MLX video artifacts will be resolved before downloading during Phase 6.5B.
3. **24 GB Unified Memory ceiling:** Long clips (`> 4–5 s`), `1080p` generation, and concurrent video+image jobs are out of scope on M4 Pro 24 GB.
4. **LTX-Video licensing:** Custom `license:other` (`LTX Model License`) requires separate review before commercial export.
5. **Temporal video QA:** Image-only reviewers (`Qwen2.5-VL`, `PhotoAgent`) can only score extracted keyframes, not temporal motion coherence.
