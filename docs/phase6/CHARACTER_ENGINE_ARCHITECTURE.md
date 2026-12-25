# Phase 6.7A — Dataset Studio, LoRA Registry & Training Studio Architecture (`M6–M16`)

## 1. Dataset Studio (`M6–M7`)
- Additive SQLite tables (Phase 6.7B): `character_datasets`, `character_dataset_items`, `dataset_versions`.
- Supports synthetic & explicitly authorized references with splits: `train` / `validation` / `held_out_eval`.
- Quality checks (non-destructive user-controlled exclusion): resolution, near-duplicate hash, blur check, `Qwen2.5-VL` assisted editable captions with trigger-token insertion (separating permanent identity from variable outfit/scene/lighting).
- Original images are never overwritten.

## 2. LoRA Registry (`M8`)
- Table: `lora_adapters` (id, name, version, file_path, byte_size, sha256, format=`safetensors`, base_model_id, base_revision, trigger_tokens, recommended_strength, license, commercial_allowed [default `False` when unknown], dataset_id, character_id, project_id, compatibility_status).
- Rejects untrusted pickle/Python files; safetensors only; dependency-safe archival (`409` if referenced).

## 3. Training Studio & Lifecycle (`M9`)
- States: `draft → validating → caching → queued → training → saving_checkpoint → previewing → completed | cancelled | failed | interrupted`.
- Runs exclusively through `Scheduler.acquire_heavy_slot(cancel_event, owner="train:...")` using `mflux-train --config ...` (`--resume` for checkpoint restart).
- Never fabricates loss curves or identity scores; logs real step/elapsed/loss/swap/disk/thermal telemetry.

## 4. Advanced Character Studio UX (`M12`)
- Preserves Graphite Black & Electric Violet design system across tabs: `Overview`, `Reference Library`, `Identity`, `Wardrobe`, `Scenes & Poses`, `Dataset`, `LoRA`, `Voice`, `Consistency Lab`.
