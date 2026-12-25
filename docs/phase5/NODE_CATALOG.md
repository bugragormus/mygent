# Phase 5 — Executable Node Catalog (14 Node Types)

All 14 node types are backed by real existing Phase 3–4 capabilities. No fake video, audio, LoRA, or unsupported model nodes are included.

| # | Type ID | Label | Inputs | Outputs | Backend Support |
|---|---|---|---|---|---|
| 1 | `text_input` | Text Input | — | `text` | Supported |
| 2 | `campaign_brief` | Campaign Brief | — | `text` | Supported |
| 3 | `creative_planner` | Creative Planner | `brief: text` (req), `character: character` (opt) | `plan: plan`, `prompt: text` | Supported (`Qwen3-4B-4bit` / rule fallback) |
| 4 | `configured_agent` | Configured Agent | `input: text` (req) | `output: text` | Supported (`AgentRuntimeService`) |
| 5 | `prompt_generation` | Prompt Generation | `text: text` (req), `character: character` (opt) | `prompt: text` | Supported |
| 6 | `image_generation` | Image Generation | `prompt: text` (req) | `image: image` | Supported (`Z-Image Turbo Q4` / `FLUX.2 Klein 4B Q4`) |
| 7 | `image_editing` | Image Editing | `image: image` (req), `prompt: text` (req) | `image: image` | Supported (`FLUX.2 Klein 4B Q4`) |
| 8 | `character_reference` | Character Reference | — | `character: character` | Supported (SQLite characters + refs) |
| 9 | `visual_quality_review` | Visual Quality Review | `image: image` (req), `prompt: text` (opt), `character: character` (opt) | `review: review`, `passed: boolean` | Supported (`Qwen2.5-VL-7B-Instruct-4bit` / manual fallback) |
| 10 | `prompt_revision` | Prompt Revision | `prompt: text` (req), `review: review` (req) | `prompt: text` | Supported (`Qwen3-4B-4bit` / rule fallback) |
| 11 | `conditional` | Conditional Branch | `condition: boolean` (opt), `review: review` (opt) | `true: any`, `false: any` | Supported |
| 12 | `bounded_retry` | Bounded Retry | `prompt: text` (req), `review: review` (opt) | `prompt: text` | Supported (`max_retries <= 3`) |
| 13 | `human_approval` | Human Approval | `image: image` (req) | `image: image` | Supported (halts at `awaiting_human_approval`) |
| 14 | `asset_output` | Asset Output | `image: image` (req) | — | Supported (exposes final asset & provenance) |
