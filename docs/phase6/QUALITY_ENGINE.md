# Phase 6 — Dual-Reviewer Quality Engine (`M2.3`)

- **General Visual Reviewer (`Qwen2.5-VL-7B-Instruct-4bit`, `mlx-vlm`):** prompt adherence, composition, visible artifacts, character reference context, structured verdict (`pass`/`retry`/`manual`).
- **Aesthetic Reward Signal (`PhotoAgent-UGC-Reward-7B-GGUF`, `llama-mtmd-cli`):** subjective 1–5 integer aesthetic score (`<answer>N</answer>`) with linear transform `(rating - 1) / 4` clearly marked uncalibrated.
- Neither model replaces the other. Both execute strictly under `Scheduler.acquire_heavy_slot`.
- Native UI integration: `QualityLabView` displays both reviews separately with a real **`Evaluate with PhotoAgent`** action.
