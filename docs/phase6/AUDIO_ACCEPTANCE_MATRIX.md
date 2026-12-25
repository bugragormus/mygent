# Phase 6.6C — Audio Requirement Acceptance Matrix

**Last updated:** 2026-12-25 · **Overall:** **`CONDITIONAL — OWNER REVIEW REQUIRED`**

| Milestone | Requirement | Status | Evidence / Reference |
|---|---|---|---|
| **M1** | Fix FFmpeg `loudnorm` 192 kHz bug → explicit `24/48 kHz` | **VERIFIED_REAL** | `processor.py`, `test_m1_loudnorm_preserves_explicit_24k_and_48k_sample_rate`, `24000 Hz` outputs |
| **M2** | Global scheduler & cancellable subprocess worker | **VERIFIED_AUTOMATED** | `adapters/audio.py`, `audio-env/worker.py`, `acquire_heavy_slot` |
| **M3** | Voice profile versioning, character voice lookup & `409` delete guard | **VERIFIED_AUTOMATED** | `audio_store.py`, `test_m3_m4_rights_defaults_character_assignment_and_dependency_safe_delete` |
| **M4** | Restrictive `commercial_allowed=False` default & `403` export gate | **VERIFIED_AUTOMATED** | `app.py`, `test_phase66c_closure.py` (`403` on MP3 commercial export) |
| **M5** | Real long-form narration (30s+ EN & 30s+ TR) | **VERIFIED_REAL** | `phase66c_longform.json` (`40.65s` EN & `36.10s` TR @ `24 kHz`) |
| **M6** | Real Turkish 2-speaker alternating dialogue (4 segments) | **VERIFIED_REAL** | `phase66c_dialogue.json` (`20.65s` @ `24 kHz` + MP3) |
| **M7** | Audio agent templates (`Script Writer`, `Voice Director`, etc.) | **PARTIAL** | Spec documented; dedicated graph/agent node wiring deferred |
| **M8** | Executable audio workflow nodes (`text_to_speech`, etc.) | **PARTIAL** | REST APIs live; visual DAG node wrappers queued next |
| **M9** | Unified Image + Voice campaigns (EN & TR) | **PARTIAL** | Image unified (`tpl-ugc-production-enhanced`) verified; combined image+audio DAG queued |
| **M10** | Native SwiftUI Audio Studio (`AVAudioPlayer` + decoded waveform) | **IMPLEMENTED_UNVERIFIED** | `AudioStudioView.swift`, compiles & `5/5` Swift tests; **`OWNER_REVIEW_REQUIRED`** |
| **M11** | Offline inference (`HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`) | **VERIFIED_REAL** | `phase66c_offline_verification.json` |
| **M12** | Short 8-model sequential mixed workload benchmark | **VERIFIED_REAL** | `phase66c_mixed_benchmark.json` (`+59.62 MB` swap delta) |
| **M13** | Full backend + Swift regression & release `.app` | **VERIFIED_AUTOMATED** | `64 passed, 1 skipped` pytest · `5 passed` Swift · `RELEASE_OK` |
| **M14** | Owner listening package (`outputs/audio-verification/`) | **OWNER_REVIEW_REQUIRED** | EN, TR, mixed, synth-ref, 40s EN, 36s TR, TR/EN dialogue, MP3 |
