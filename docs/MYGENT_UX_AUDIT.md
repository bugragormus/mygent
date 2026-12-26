# MyGent — Product UX & Functional Integration Audit

**Date:** 2026-12-26  
**Scope:** Complete read-only audit of all **16 SwiftUI workspaces**, all **104 backend FastAPI routes**, and the end-to-end campaign journey.  
**Status:** Release preparation and new feature development are **PAUSED**. No code was redesigned or modified during this audit.

---

## 1. Executive Summary

MyGent has a strong local AI engine: 10 verified local models, a global resource scheduler, isolated standalone runtimes (`uv`, Python `3.12.16`, `mflux`, `mlx-lm`, `mlx-vlm`, `audio-env`, `llama.cpp`, LGPL static `FFmpeg 7.1.1`), SQLite WAL persistence (schema v10), license enforcement, and `82` passing backend tests.

However, **the macOS application exposes those engines like separate developer utilities rather than a unified creative product**:
- **~30+ backend endpoints** (voice profiles, dialogue, dataset item import/editing/snapshots, LoRA import/editing, video scene/audio/subtitle editing, audio export, job resume/delete, runtime/adapter probes) have **no UI controls at all**.
- **Critical user-facing defects** exist in active screens (e.g., `VideoStudioView` preview sends no auth header → `HTTP 401`; `EnhancementStudioView` lists audio/video files in an image upscaler; `Campaign Packager` ZIP export has no API route or UI; `Character Studio` cannot remove or reorder attached references).
- **Basic desktop app expectations** are missing across several workspaces: renaming, duplicating, deleting, searching/filtering, media-type previews, and dependency-safe deletion explanations.
- **Developer jargon leaks into primary UIs** (raw JSON error strings, model IDs/revisions, unlabelled sliders like `cfg_weight`/`exaggeration`/`W`/`H`, and `BACKEND DURDU` when externally connected — fixed in latest patch `0ab07f5`).

---

## 2. Backend-to-UI Capability Matrix

Legend: **CONNECTED** (usable in UI) · **PARTIAL** (subset of capability exposed) · **MISSING_UI** (backend exists, no UI control) · **BROKEN_UI** (UI calls it incorrectly / fails) · **BACKEND_INTERNAL** (Python module exists, no HTTP route or UI).

### System, Health & Hub
| Backend Capability / Endpoint | Status | Notes / Gap |
|---|---|---|
| `GET /health`, `GET /system` | CONNECTED | Used by `Overview` & `Settings`. |
| `GET /events` (SSE) | CONNECTED | Drives live updates in `StudioViewModel`. |
| `GET /models`, `GET /models/status` | CONNECTED | All 10 installed models seeded (`4719e6c`). |
| `GET /hub/search` | CONNECTED | In `Model Hub → Discover`. |
| `POST /models/download`, `cancel`, `resume`, `GET /models/downloads` | CONNECTED | In `Model Hub → Downloads`. |
| `GET /hub/adapters`, `GET /hub/runtimes` | **MISSING_UI** | Never called by Swift app; users cannot inspect runtime health/paths from UI. |
| `GET /training/readiness` | CONNECTED | Shown in `Dataset & LoRA → Training`. |

### Jobs & Image Generation
| Backend Capability / Endpoint | Status | Notes / Gap |
|---|---|---|
| `GET /jobs`, `GET /jobs/{id}` | CONNECTED | Listed in `Image Studio → Queue`. |
| `POST /jobs/generate` | CONNECTED | Now routes `character_id` + `reference_asset_ids` (`4719e6c`). |
| `POST /jobs/{id}/cancel` | CONNECTED | `Stop` / `Durdur` button in Queue. |
| `POST /jobs/{id}/resume` | **MISSING_UI** | Implemented in `APIClient.swift:95`, **never wired to any button**. |
| `DELETE /jobs/{id}` | **MISSING_UI** | Implemented in `APIClient.swift:99`, **never wired to any button**. |

### Assets & Import
| Backend Capability / Endpoint | Status | Notes / Gap |
|---|---|---|
| `GET /assets`, `GET /assets/{id}/file` | PARTIAL | Image thumbnails work; audio/video show static icon placeholders with no inline playback in Inspector. |
| `POST /assets/import` | CONNECTED | Multi-file `NSOpenPanel` + drag-and-drop added (`e0271fb`). |
| `GET /assets/{id}/export` | CONNECTED | Internal & Commercial export buttons work; commercial blocked (`403`) on `restricted`. |
| `POST /assets/{id}/approve` | PARTIAL | `Approve` button passes `commercialExport: false`; no clear commercial-approval workflow. |
| `DELETE /assets/{id}` | CONNECTED | Confirmation dialog exists; no dependency explanation if used by a Character/Dataset/Video. |
| `GET /assets/{id}/reviews`, `POST /assets/{id}/evaluate-aesthetic` | PARTIAL | Wired in `Quality Lab`, minimal comparison view. |
| `POST /assets/{id}/upscale` | PARTIAL | Wired in `Enhancement Studio`, **no non-image filter** (audio/video appear in source list). |
| Rename / edit asset label / tags / media-type filter | **MISSING_UI / NO_API** | Users can only search `prompt` / `modelID` in `Assets`. |

### Characters
| Backend Capability / Endpoint | Status | Notes / Gap |
|---|---|---|
| `GET/POST/PUT/DELETE /characters` | CONNECTED | Full CRUD with version history. |
| `POST /characters/{id}/references` | CONNECTED | Direct file import + existing Asset picker (`e0271fb`). |
| `GET /characters/{id}/versions` | CONNECTED | Displayed as raw mono lines (`v1 · note · style`). |
| Remove / reorder reference images | **MISSING_UI / NO_API** | Cannot detach a mistakenly added reference or set primary reference order. |
| Assign Voice Profile / LoRA to Character | **MISSING_UI / NO_API** | Character Studio has no voice or LoRA selector. |

### Projects & Assignments
| Backend Capability / Endpoint | Status | Notes / Gap |
|---|---|---|
| `GET/POST/PUT/DELETE /projects` | CONNECTED | Search, edit, confirmed delete exist. |
| `GET /projects/{id}/assignments`, `POST /projects/{id}/assignments` | PARTIAL | Shows **raw UUIDs** for assigned characters/agents instead of names; no **unassign** control or endpoint. |
| `GET /projects/{id}/assets` | PARTIAL | Text-only bullet list; no thumbnails or navigation to open asset. |
| Project switcher in global sidebar/toolbar | **MISSING_UI** | Active project does not filter `Assets`, `Characters`, `Audio`, `Video`, or `Image Studio`. |

### Agents
| Backend Capability / Endpoint | Status | Notes / Gap |
|---|---|---|
| `GET/POST/PUT/DELETE /agents` | CONNECTED | CRUD exists in `AgentStudioView`. |
| `GET/POST /agents/{id}/memory` | PARTIAL | Can add memory entries; no **delete/edit** memory or clear project-scope explanation. |
| `GET /agents/{id}/executions` | CONNECTED | Read-only log. |
| Run single agent directly / test prompt | **MISSING_UI / NO_API** | Cannot execute or dry-run an agent from Agent Studio. |

### Workflows & Visual Graph Editor
| Backend Capability / Endpoint | Status | Notes / Gap |
|---|---|---|
| `GET/POST/DELETE /workflows`, `POST /workflows/{id}/cancel` | CONNECTED | In `Production`. |
| `GET/POST/DELETE /workflow-definitions` | PARTIAL | Backend routes exist; no dedicated template management UI. |
| `GET /graph-catalog`, `GET/PUT/DELETE /graphs`, `duplicate`, `publish`, `validate`, `run` | PARTIAL | `VisualWorkflowStudioView` connects core graph actions; **no automated campaign preset wizard**. |
| `GET /graph-runs`, `cancel`, `approve` | CONNECTED | Live states exist; no combined image+audio+video approval summary. |

### Audio Studio
| Backend Capability / Endpoint | Status | Notes / Gap |
|---|---|---|
| `GET /audio/models`, `GET /audio/assets`, `POST /audio/generate`, `GET /audio/assets/{id}/file` | CONNECTED | Works end-to-end; Chatterbox HiFiGAN clipping fixed (`0ab07f5`). |
| `POST /audio/dialogue` (multi-speaker) | **MISSING_UI** | No dialogue script builder or speaker assignment UI. |
| `GET/POST/PUT/DELETE /voices`, `GET /voices/{id}/versions` | **MISSING_UI** | Backend voice profile CRUD + versioning has **no management screen** (only read-only picker). |
| `POST /audio/assets/{id}/export` | **MISSING_UI** | No Internal/Commercial audio export button in Audio Studio. |
| Rename / delete / search / filter audio assets | **MISSING_UI / NO_API** | Audio history list has no delete, search, or language filter. |
| Language-model auto-sync (Kokoro EN-only vs Chatterbox TR) | **MISSING_UI** | Users can leave `tr` selected on `Kokoro` and hit an error. |

### Video Studio
| Backend Capability / Endpoint | Status | Notes / Gap |
|---|---|---|
| `GET/POST /video/projects`, `GET /video/renders`, `POST /video/projects/{id}/render` | CONNECTED | Basic project create & render. |
| Video preview playback (`AVPlayer`) | **BROKEN_UI** | `VideoStudioView.swift:91` passes raw authenticated URL to `AVPlayer(url:)` **without `Authorization: Bearer` header** → fails with `401`. |
| Edit scenes, reorder, duration, Ken Burns motion, transitions | **MISSING_UI** | No timeline/scene editor UI despite assembler supporting all of them. |
| Attach voiceover, BGM, volume, fade, UTF-8 SRT subtitles | **MISSING_UI** | Users cannot select an Audio Studio track or edit subtitles in Video Studio. |
| `DELETE` / rename video project or render | **MISSING_UI / NO_API** | No delete or rename for video projects or renders. |
| Stale subtitle text | DEFECT | Header still says `FFmpeg 9.1` instead of managed **LGPL FFmpeg 7.1.1 (VideoToolbox)**. |

### Datasets, LoRA & Training
| Backend Capability / Endpoint | Status | Notes / Gap |
|---|---|---|
| `GET/POST /datasets`, `GET /datasets/{id}/items`, `POST .../caption` | PARTIAL | Can create dataset and trigger captioning on existing items. |
| `POST /datasets/{id}/items` (add/import images) | **MISSING_UI** | Cannot actually add images to a dataset from the UI. |
| `PATCH /datasets/{id}/items/{item_id}` (edit caption / split) | **MISSING_UI** | Cannot edit captions or change `train`/`val`/`held_out_eval` split. |
| `POST /datasets/{id}/snapshot`, `GET /datasets/{id}/versions` | **MISSING_UI** | No version history or immutable snapshot button. |
| `GET /datasets/{id}/training-manifest` | **MISSING_UI** | No manifest preview/export. |
| `GET/DELETE /loras` | CONNECTED | Read & delete exist. |
| `POST /loras` (import `.safetensors`), `PATCH /loras/{id}` (strength/archive) | **MISSING_UI** | Cannot import or configure a LoRA adapter from the UI. |

### Unified Campaign Packaging
| Backend Capability | Status | Notes / Gap |
|---|---|---|
| `campaign_packager.py` (5 templates, `UnifiedCampaignApproval`, safe ZIP export) | **BACKEND_INTERNAL** | Exists only as Python module; **no HTTP endpoint and no SwiftUI UI**. |

---

## 3. Screen-by-Screen Audit (All 16 Workspaces)

1. **Overview (`Genel Bakış`):** Clean KPI tiles (`Free Disk`, `Memory Free`, `Worker Mode`, `Agent Mode`, `Jobs`, `Assets`). Still exposes developer terms (`Worker Mode: mflux`, `Agent Mode: mlx`). No "Start a Campaign" primary guided action; no audio/video counts.
2. **Projects (`Projeler`):** Functional CRUD + confirmed delete. **Gaps:** Assignments print raw UUIDs instead of names; no unassign; project assets are plain text without thumbnails; no active-project scope across other workspaces.
3. **Characters (`Karakterler`):** Direct multi-file import + drag-and-drop added (`e0271fb`). **Gaps:** Cannot detach/delete individual reference images, cannot reorder references, cannot assign a voice profile or LoRA, version history renders as raw mono text, duplicate-character missing.
4. **Image Studio (`Görsel Stüdyosu`):** Now has explicit `Mode & Character` (`Text-to-Image` / `Character Ref`) and FLUX.2 routing (`4719e6c`). **Gaps:** `W`, `H`, `Steps`, `Seed` are terse single-letter fields with no preset aspect ratios (`1:1`, `4:5`, `9:16`, `16:9`) or tooltips; no `Resume`/`Delete` buttons for jobs; no inline prompt-edit/negative-prompt controls; no progress percentage indicator (only spinner).
5. **Production (`Üretim`):** Can submit brief + shot count. **Gaps:** Does not integrate `Audio Studio`, `Video Studio`, `Enhancement`, or `campaign_packager.py` ZIP export; users must hop between 5 separate screens manually to finish one campaign.
6. **Agent Studio (`Ajan Stüdyosu`):** CRUD and memory exist. **Gaps:** No single-agent "Test Run"; memory entries cannot be deleted/edited; developer-oriented parameter fields; no template picker distinction.
7. **Workflows (`İş Akışları`):** Native node canvas works. **Gaps:** Steep learning curve for non-technical creators; no one-click "New Campaign Graph" wizard; no unified multi-media approval panel at human approval nodes.
8. **Enhancement (`İyileştirme`):** Clear original/enhanced side-by-side layout. **Gaps:** Source list includes **non-image assets** (audio/video); `@State splitRatio` is unused (no interactive before/after slider); no batch upscale; no quick link to send enhanced image directly to Video Studio or Assets.
9. **Audio Studio (`Ses Stüdyosu`):** Real Kokoro & Chatterbox generation works; clipping fixed (`0ab07f5`). **Gaps:** Missing Voice Profile CRUD UI, missing Multi-Speaker Dialogue UI, missing Audio Export (internal/commercial), missing Delete/Rename/Search/Filter, raw jargon sliders (`exaggeration`, `cfg_weight`, `temperature`) without plain-language tooltips, no automatic model↔language guard (Kokoro vs TR).
10. **Video Studio (`Video Stüdyosu`):** **Broken `AVPlayer` auth (`401`)**, zero UI for scene reordering/durations/motions/transitions, zero UI for attaching voiceover/BGM/subtitles, stale `FFmpeg 9.1` copy, no project/render delete or rename.
11. **Datasets & LoRA (`Veri Seti & LoRA`):** Read-only views dominate. **Gaps:** Missing `Add Items`, `Edit Caption/Split`, `Create Snapshot`, `View Versions`, `Export Manifest`, `Import LoRA (.safetensors)`, and `Edit/Archive LoRA` controls.
12. **Quality Lab (`Kalite Lab`):** Runs `Qwen2.5-VL` and `PhotoAgent`. **Gaps:** No side-by-side comparative rubric view, no one-click "Revise Prompt & Regenerate", no filtering by verdict/score.
13. **Model Hub (`Model Merkezi`):** Now shows live `installed · registered` counts across all 10 installed models (`4719e6c`). **Gaps:** No runtime health panel (`GET /hub/runtimes`), no plain-language "Best For" guide, raw repo paths & revision hashes dominate cards.
14. **Assets (`Görseller`):** Import + drag-and-drop + search + export work. **Gaps:** No media-type filter (`Images / Audio / Video / Imported / Restricted`), no inline audio/video playback in Inspector, no rename/tag editing, no dependency warning before deletion.
15. **Runtime Setup (`Kurulum`):** Refactored into 8 friendly status cards + collapsible Technical Details (`4719e6c`). **Gaps:** Developer-mode fallback messaging could guide users cleanly on how to verify runtimes without terminal commands.
16. **Settings (`Ayarlar`):** Appearance, Language, unified Connection badge, and collapsible `Advanced (Developer)` section (`4719e6c`); external backend badge fixed (`0ab07f5`). **Gaps:** No global default export folder selector; no "Reset UI Layout" or diagnostic bundle export.

---

## 4. End-to-End Campaign Journey Audit

Goal: **Brief → Product/Character Consistency → Enhancement → Ad Copy → Narration → Video → Combined Approval → Approved ZIP Export.**

| Stage | Current State | Manual Step That Should Be Automated |
|---|---|---|
| 1. Brief & Campaign Setup | Separate `Production`, `Projects`, `Characters` screens | Single guided "New Campaign" flow capturing brief, language, aspect ratio, product photo, and optional character. |
| 2. Visual Generation | `Image Studio` + `Production` | Auto-select `FLUX.2 Klein 4B` whenever product or character references exist; auto-apply prompt presets & aspect ratios. |
| 3. Quality Check & Enhancement | Manual hop to `Quality Lab` → `Enhancement Studio` | Optional auto-review + one-click "Enhance Selected" / "Regenerate" inside the campaign. |
| 4. Ad Copy & Script | Scattered in `Production` planner output | Editable Copy & Voiceover Script card directly linked to Audio Studio. |
| 5. Voiceover / Narration | Manual copy-paste into `Audio Studio` | Auto-send approved script to `Kokoro` (EN) or `Chatterbox` (TR), auto-match language↔model, attach resulting WAV automatically. |
| 6. Video Assembly | **Blocked in UI** (no scene/audio/subtitle editor + `401` preview) | One-click auto-populate scenes, voiceover, and SRT subtitles into Video Studio with working authenticated preview. |
| 7. Combined Approval & ZIP Export | **No API/UI** (`campaign_packager.py` is backend-only) | Unified review screen showing all images + audio + video + rights badges, single Approve action, and commercial-safe ZIP export. |

---

## 5. Prioritized Defect & Gap List

### P0 — Broken Functionality / Core Journey Blockers
1. **Video Studio preview fails with `HTTP 401`** (`VideoStudioView.swift:91` — `AVPlayer(url:)` omits `Authorization: Bearer`).
2. **Video Studio has no scene, audio, or subtitle editing UI** (cannot complete a video campaign inside the app).
3. **Unified Campaign Packaging (`campaign_packager.py`) has no HTTP API or SwiftUI UI** (no brief-to-ZIP flow in the app).
4. **Audio Studio missing Voice Profile CRUD, Dialogue builder, and Export API wiring.**
5. **Character Studio cannot remove or reorder attached reference images.**

### P1 — Major Usability & Missing Integration Gaps
6. **Dataset & LoRA Studio missing write controls:** add items, edit captions/splits, snapshots/versions, LoRA `.safetensors` import & edit.
7. **Enhancement Studio lists non-image assets (WAV/MP3/MP4)** in the upscaler source picker.
8. **Assets Inspector lacks inline audio/video playback, media-type filters, and rename/metadata editing.**
9. **Projects show raw UUIDs for assignments** instead of character/agent names, and lack unassign controls.
10. **Job Queue lacks `Resume` and `Delete` UI** despite existing `APIClient` methods.
11. **Audio Studio allows selecting incompatible model/language pairs** (`Kokoro` + `tr`) before failing at submit.
12. **Model Hub / Settings lack a UI for `GET /hub/runtimes` and `GET /hub/adapters`.**

### P2 — Polish, Labeling, Localization & Developer-Tool Feel
13. **Terse/unlabeled parameters:** `W`/`H`/`Steps`/`Seed` (no aspect presets), Audio `exaggeration`/`cfg_weight`/`temperature` (no plain-language labels/tooltips).
14. **Stale label copy:** `VideoStudioView` still says `FFmpeg 9.1` instead of managed **LGPL FFmpeg 7.1.1 (VideoToolbox)**.
15. **Raw UUID / mono strings in user-facing lists** (Character version history, Project asset list, `Overview` technical terms like `Worker Mode: mflux`).
16. **Unused `@State splitRatio`** in `EnhancementStudioView` (before/after slider not wired).
17. **2 non-fatal Swift 6 `@Sendable` closure warnings** in `ContentView.swift` (`handleDroppedFileURLs`).
18. **Global project context switcher missing** across workspaces.

---

## 6. Recommended Next Step

Wait for the **new product UX / design specification** before modifying any UI or adding endpoints. All existing engines, models, user data (`studio.sqlite`), and security/licensing guarantees remain intact.
