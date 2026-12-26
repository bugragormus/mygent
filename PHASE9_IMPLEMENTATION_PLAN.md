# Phase 9 — Product Experience & Functional Integration Plan

**Status:** **PLANNING ONLY — awaiting owner review before implementation.**  
**Constraints:** No new model downloads. Preserve all 10 installed models, existing `studio.sqlite` data, standalone runtimes (`~/Library/Application Support/MyGent/`), global resource scheduler, security controls, and license protections.  
**Basis:** [MYGENT_UX_AUDIT.md](docs/MYGENT_UX_AUDIT.md) (104 backend routes, 16 SwiftUI workspaces, end-to-end campaign audit).

---

## 1. Product Vision & Information Architecture

MyGent shifts from a collection of 16 developer-facing studio panels into a **guided creative production app** with two clear navigation tiers:

### Primary Navigation (Creative Workflow)
1. **Home** — Dashboard with active campaigns, quick-start cards (*New Campaign*, *New Character*, *New Product*), and concise system readiness badge.
2. **Projects** — Brand/client containers. Selecting a project sets an **optional global scope** that filters Campaigns, Characters, Products, and Library.
3. **Campaigns** — Guided brief-to-delivery orchestrator (replaces image-only *Production*): brief → storyboard → consistent images → QA → enhancement → ad copy → narration → subtitled MP4 → unified approval → ZIP export.
4. **Characters** — Text-to-identity Character Creator (zero external uploads required): generate portrait candidates → approve identity → generate consistent reference views → optional file import, remove/reorder references, voice assignment.
5. **Products** — Dedicated Product Studio: import real product photos or generate fictional products → lock approved product references → propagate locked references into every campaign generation and QA request.
6. **Library** — Unified media browser (`All / Images / Audio / Video / Imported / Restricted`) with inline image, audio, and authenticated video playback, metadata editing, dependency-safe deletion, and internal/commercial export.

### Advanced / Power-User Section (Collapsible Sidebar Group)
- **Image Studio** (manual T2I / Edit / Character+Product Ref controls)
- **Enhancement** (SeedVR2 3B upscaling, image-only filter, interactive before/after slider)
- **Audio Studio** (Kokoro EN / Chatterbox TR, Voice Profile CRUD, Multi-Speaker Dialogue, export)
- **Video Studio** (timeline/scene editor, reordering, motion, VO/BGM mix, SRT editor, authenticated `AVPlayer`)
- **Quality Lab** (Qwen2.5-VL + PhotoAgent rubric comparison & prompt revision)
- **Agent Studio** (configured agents, real execution test-run, memory CRUD)
- **Workflows** (native node-graph editor + template runner)
- **Datasets & LoRA** (item import, caption/split edit, snapshots, manifest, `.safetensors` LoRA import/edit)
- **Model Hub** (10 installed models, plain-language roles, HF discovery, runtime health panel)
- **Runtime Setup** (8 readiness cards + collapsible Technical Details)
- **Settings** (Appearance, Language, unified Connection status, collapsible `Advanced (Developer)`)

---

## 2. Backward-Compatible Database Migrations (`db.py`: v10 → v11)

Append-only migration `11` — **no drops, no destructive rewrites, zero loss of existing user data**:

```sql
-- 1. Products (Product Studio)
CREATE TABLE IF NOT EXISTS products (
    id TEXT PRIMARY KEY,
    project_id TEXT REFERENCES projects(id) ON DELETE SET NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT '',
    brand_name TEXT NOT NULL DEFAULT '',
    reference_asset_ids_json TEXT NOT NULL DEFAULT '[]',
    locked_reference_ids_json TEXT NOT NULL DEFAULT '[]',
    is_locked INTEGER NOT NULL DEFAULT 0,
    is_synthetic INTEGER NOT NULL DEFAULT 0,
    commercial_status TEXT NOT NULL DEFAULT 'restricted',
    schema_version INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- 2. Persistent Campaigns (Campaign Orchestrator)
CREATE TABLE IF NOT EXISTS campaigns (
    id TEXT PRIMARY KEY,
    project_id TEXT REFERENCES projects(id) ON DELETE SET NULL,
    template_id TEXT NOT NULL DEFAULT 'tpl-unified-media-campaign',
    name TEXT NOT NULL,
    brief TEXT NOT NULL,
    language TEXT NOT NULL DEFAULT 'tr',
    aspect TEXT NOT NULL DEFAULT '9:16',
    scene_count INTEGER NOT NULL DEFAULT 3,
    character_id TEXT REFERENCES characters(id) ON DELETE SET NULL,
    product_id TEXT REFERENCES products(id) ON DELETE SET NULL,
    voice_profile_id TEXT REFERENCES voice_profiles(id) ON DELETE SET NULL,
    status TEXT NOT NULL DEFAULT 'draft',
    current_stage TEXT NOT NULL DEFAULT 'brief',
    storyboard_json TEXT NOT NULL DEFAULT '[]',
    ad_copy TEXT NOT NULL DEFAULT '',
    narration_script TEXT NOT NULL DEFAULT '',
    video_project_id TEXT REFERENCES video_projects(id) ON DELETE SET NULL,
    video_render_id TEXT REFERENCES video_renders(id) ON DELETE SET NULL,
    audio_asset_id TEXT,
    subtitles_json TEXT NOT NULL DEFAULT '[]',
    approval_state_json TEXT NOT NULL DEFAULT '{}',
    package_path TEXT,
    package_sha256 TEXT,
    error_message TEXT,
    schema_version INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- 3. Ordered Campaign Media Items (links images/audio/video/copy to campaign stages)
CREATE TABLE IF NOT EXISTS campaign_items (
    id TEXT PRIMARY KEY,
    campaign_id TEXT NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    scene_index INTEGER NOT NULL DEFAULT 0,
    kind TEXT NOT NULL, -- image | enhanced_image | audio | video | subtitle | copy
    asset_id TEXT,
    prompt TEXT NOT NULL DEFAULT '',
    qa_status TEXT NOT NULL DEFAULT 'pending', -- pending | passed | inconsistent | failed
    qa_summary TEXT NOT NULL DEFAULT '',
    approved INTEGER NOT NULL DEFAULT 0,
    commercial_allowed INTEGER NOT NULL DEFAULT 0,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

-- 4. Optional voice & project scope columns on existing characters table (ALTER guarded in Python)
-- characters.project_id TEXT NULL
-- characters.voice_profile_id TEXT NULL
-- characters.primary_reference_id TEXT NULL
```

---

## 3. Backend Changes & Correctness Fixes

### A. Reference Propagation & Product Consistency
- Extend `GenerationRequest` with optional `product_id: str | None = None`.
- In `POST /jobs/generate` and `scheduler/runner.py`:
  - Automatically resolve **character `reference_asset_ids`** AND **locked product `locked_reference_ids`** (combined up to model limit, prioritizing locked product + primary character references).
  - Require a reference-capable model (`image-edit` capability, i.e., `flux2-klein-4b-q4`) whenever locked product or character references exist; fail explicitly with an actionable error instead of silently dropping references.
  - Propagate the most restrictive `commercial_status` across **all** parent/reference assets (character + product + source edit).
- In QA (`Qwen2.5-VL` review): pass **locked product reference image(s)** and **character reference image(s)** alongside the generated image so inconsistent products/characters are flagged `qa_status = "inconsistent"` (not passed blindly).

### B. Configured-Agent Execution Integrity
- Audit and eliminate any placeholder/rule-only fallback when an agent is explicitly configured for MLX inference (`mlx-lm` / `mlx-vlm`).
- Add `POST /agents/{agent_id}/run` (dry-run / single-shot test execution through the global scheduler) and `DELETE /agents/{agent_id}/memory/{memory_id}`.
- Enforce strict `project_id` scoping on agent memory reads/writes and asset queries.

### C. Incomplete-Package Approval & Unified ZIP Export
- Expose existing `backend/src/studio/production/campaign_packager.py` via real HTTP routes:
  - `GET/POST/PUT/DELETE /campaigns`, `POST /campaigns/{id}/duplicate`
  - `POST /campaigns/{id}/plan` (Qwen3 storyboard + ad copy + narration script, stripping `<think>`)
  - `POST /campaigns/{id}/generate-scenes` (runs scheduler-queued image gen with locked product + character refs)
  - `POST /campaigns/{id}/qa` (runs Qwen2.5-VL consistency QA + optional PhotoAgent rating against locked refs)
  - `POST /campaigns/{id}/enhance` (runs SeedVR2 3B on selected scenes)
  - `POST /campaigns/{id}/narrate` (auto-routes EN → Kokoro, TR → Chatterbox with DC-removal/peak-norm fix)
  - `POST /campaigns/{id}/assemble-video` (creates/updates `video_project` + renders LGPL FFmpeg 7.1.1 `h264_videotoolbox` MP4 + UTF-8 SRT `mov_text`)
  - `POST /campaigns/{id}/approve` (**rejects HTTP 400** if any required asset is missing, unreviewed, or marked `qa_status == "inconsistent"`)
  - `GET /campaigns/{id}/export?mode=internal|commercial` (**re-evaluates** commercial rights and SHA-256 across every packaged asset at export time; blocks `HTTP 403` if any asset is `restricted` or unapproved)

### D. Character Creator & Product Studio APIs
- **Character Creator (zero external uploads):**
  - `POST /characters/generate-candidates` (generates 2–4 portrait candidates from text description via `z-image-turbo-q4`)
  - `POST /characters/{id}/approve-identity` (locks chosen portrait as `primary_reference_id`)
  - `POST /characters/{id}/generate-references` (generates consistent multi-angle / lighting / outfit reference views from the locked portrait via `flux2-klein-4b-q4`)
  - `DELETE /characters/{id}/references/{asset_id}` (detach reference)
  - `PUT /characters/{id}/references/order` (reorder references, setting primary)
- **Product Studio:**
  - `GET/POST/PUT/DELETE /products`, `POST /products/{id}/duplicate`
  - `POST /products/{id}/generate-candidates` (fictional product from text)
  - `POST /products/{id}/references` (attach imported or generated photo), `DELETE /products/{id}/references/{asset_id}`, `PUT /products/{id}/lock`

### E. Missing CRUD, Playback, Dependency & Stale-State Fixes
- **Authenticated video playback:** Download render bytes via `Authorization: Bearer` to an app-scoped temp cache (matching `AudioStudioView`) before creating `AVPlayer(url:)` — fixes `HTTP 401` in `VideoStudioView`.
- **Video editing:** Add `PUT /video/projects/{id}` and `DELETE /video/projects/{id}` / `DELETE /video/renders/{id}` + UI for scenes, reorder, durations, motion, VO/BGM selection, and SRT editor.
- **Audio Studio:** Wire existing `POST/PUT/DELETE /voices`, `POST /audio/dialogue`, `POST /audio/assets/{id}/export`; add `DELETE /audio/assets/{id}` and auto-guard incompatible `Kokoro` + `tr` pairs.
- **Assets & Library:** Add `PATCH /assets/{id}` (rename label, notes, project_id), `GET /assets?media_type=&project_id=&commercial_status=`, and dependency checks before `DELETE` (report which Character/Product/Campaign/Video references the asset).
- **Jobs:** Wire existing `POST /jobs/{id}/resume` and `DELETE /jobs/{id}`.
- **Projects:** Return resolved character/agent names alongside IDs in `/projects/{id}/assignments`, and add `DELETE /projects/{id}/assignments`.
- **Datasets & LoRA:** Wire existing `POST /datasets/{id}/items`, `PATCH /datasets/{id}/items/{item_id}`, `POST /datasets/{id}/snapshot`, `GET /datasets/{id}/versions`, `GET /datasets/{id}/training-manifest`, `POST /loras`, `PATCH /loras/{id}`.
- **Model Hub:** Wire `GET /hub/runtimes` and `GET /hub/adapters` into a Runtime Health panel.
- **Stale selection safety:** On any delete/project switch, clear orphaned `selected*ID` state across `StudioViewModel`.

---

## 4. Implementation Milestones (P9.0 – P9.6)

| Milestone | Scope | Key Exit Criteria |
|---|---|---|
| **P9.0** | SQLite v11 migration + `products` & `campaigns` stores + reference propagation & QA consistency backend | Migration preserves existing `studio.sqlite`; unit + integration tests confirm locked product+char refs propagate and inconsistent products fail QA. |
| **P9.1** | Character Creator backend + UI (text-to-portrait → approve identity → consistent refs + remove/reorder + voice link) | Create a character from text with **0 uploaded files**, approve portrait, generate consistent refs, remove/reorder them, persist across restart. |
| **P9.2** | Product Studio backend + UI (import real photo OR generate fictional product → lock references) | Import/generate a lamp product, lock reference, verify `DELETE` dependency warning and commercial rights inheritance. |
| **P9.3** | Authenticated `AVPlayer` fix + Video scene/audio/SRT editor + Audio Voice CRUD/Dialogue/Export + Library filters/playback/rename | Play rendered MP4 without `401`; edit scenes, VO, and Turkish SRT in UI; create/edit/delete voice profile; filter Library by media type. |
| **P9.4** | Campaign Orchestrator backend routes (wrapping `campaign_packager.py`) + guided SwiftUI wizard + incomplete-package rejection | Run full brief-to-ZIP flow with persistent stage tracking; verify approval rejects missing/inconsistent items; verify commercial ZIP blocks `restricted` assets. |
| **P9.5** | New Primary/Advanced navigation shell, global Project switcher, contextual CRUD/duplicate/retry/cancel, TR/EN polish, Swift 6 warning cleanup | Zero dead controls, zero raw JSON errors, zero UUID-only lists, clean Dark/Light + TR/EN across Primary & Advanced sections. |
| **P9.6** | **Mandatory Real End-to-End UI Acceptance Test** + full regression suites + DMG rebuild | Complete the lamp campaign strictly through the native macOS UI (details below). |

---

## 5. Mandatory End-to-End Acceptance Test (P9.6)

Executed **exclusively through the native macOS UI** (no scripts injecting records, no mocks), using existing installed models and **no new downloads**:
1. Create a fictional **Character** purely from text (**0 external uploads**), generate portrait candidates, approve identity, generate consistent reference views.
2. Create a fictional **Lamp Product** in **Product Studio**, approve and lock its product reference.
3. Launch a **Turkish Campaign** in **Campaigns** linked to the project, character, and locked lamp product:
   - Storyboard & Turkish ad copy/narration script (Qwen3).
   - **3 consistent scene images** generated with locked lamp + character refs (`FLUX.2 Klein 4B`).
   - Consistency QA explicitly **tested to reject** an intentionally inconsistent product image.
   - Real **Turkish narration** (`Chatterbox Multilingual V3`, clean post-clipping fix).
   - Playable **subtitled MP4** (`LGPL FFmpeg 7.1.1` `h264_videotoolbox` + `mov_text`, plays inside app without `401`).
4. Verify **incomplete-package approval is rejected** when an asset is missing or QA-inconsistent.
5. Approve the complete campaign and export a **valid approved ZIP package**, verify contents and SHA-256 manifest.
6. Confirm persistence after quitting and relaunching the app.

---

## 6. Explicit Non-Goals & Safeguards
- No new model downloads, no generative video, no long LoRA training runs.
- No destructive schema resets; existing `studio.sqlite` and `~/.cache/huggingface/hub` stay untouched.
- No public release, purchases, or fabricated test/QA results.
- Global resource scheduler remains single-owner across all heavy inference jobs.

**Next step:** Owner reviews and approves (or adjusts) this plan before P9.0 implementation begins.
