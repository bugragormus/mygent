# Phase 6.7A — Remaining Issues & Phase 6.9 Verification Backlog

## Phase 6.9 Verification Backlog (Explicitly Preserved — NOT Verified by Owner Audio Sign-Off)
1. Independent real execution evidence for all 4 audio agents (`script-writer`, `voice-director`, `narration-producer`, `dialogue-producer`).
2. **Release-blocking:** Combined image + audio human approval scope (explicitly approving both image and audio IDs together).
3. Real character voice assignment inference evidence (showing assigned voice changes actual synthesis output).
4. Historical voice profile dependency verification on published workflows.
5. Second 8-model mixed workload cycle & `Kokoro` cold vs warm RTF breakdown.
6. Combined campaign quality failure & bounded regeneration branch.
7. Segment regeneration & failed-segment recovery evidence.
8. Comprehensive OS-level offline network isolation (beyond env vars).
9. Extended stability soak benchmark (requires explicit owner approval).
10. VoiceOver & accessibility verification.
11. **Release-blocking:** Commercial packaging, code signing, notarization, and clean-Mac installation.

## Phase 6.7A Open Items
- `mflux-train` smoke test not yet executed (awaiting explicit owner approval).
- No local `.safetensors` LoRA adapters imported yet.
- Multi-reference FLUX.2 (`--image-paths`) backend API wiring queued for Phase 6.7B Priority A.
