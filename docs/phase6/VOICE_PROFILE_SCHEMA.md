# Phase 6.6A — Persistent Voice Profile Schema (`M4`)

## Table: `voice_profiles` (SQLite, additive migration in Phase 6.6B)
- `id`: UUID primary key
- `name`, `description`: TEXT
- `model_id`, `model_revision`: TEXT (pinned)
- `language`: TEXT (`"en"`, `"tr"`, etc.)
- `preset_voice`: TEXT | NULL (for Kokoro presets)
- `reference_audio_path`: TEXT | NULL (local, outside Git, deletable)
- `reference_transcript`: TEXT | NULL (where required by model)
- `style_params`: JSON (speed, exaggeration/emotion, seed — only model-supported fields)
- `project_id`, `character_id`: TEXT | NULL (explicit assignment; visual character references never auto-infer voice)
- `consent_confirmed`: BOOLEAN (mandatory `true` for any reference audio upload)
- `consent_note`: TEXT (owner / authorization record)
- `synthetic_label`: BOOLEAN (always `true` for generated outputs)
- `version`: INTEGER (immutable version history)
- `created_at`, `updated_at`: ISO-8601 UTC

Reference audio files may be deleted on demand while keeping metadata audit records intact.
