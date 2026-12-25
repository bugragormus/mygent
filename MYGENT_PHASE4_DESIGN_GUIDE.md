# MyGent — Phase 4: Native macOS Design & UX Specification

Version 1.0 · 25 December 2026 · Implementation contract for Antigravity

## 1. Mission and boundaries
Transform the existing functional application into a professional, local-first creative workstation. Preserve Phase 3 functionality, SQLite migrations, user data, global inference scheduler, cancellation, license enforcement, authentication and actual inference. Do not replace the backend or introduce cloud dependencies. No video, LoRA, new model downloads, visual graph editor or commercial release in this phase. No fake data, simulated progress or decorative nonfunctional controls. A feature without a supported API must be explicitly unavailable or implemented as a narrowly scoped, tested API extension after documenting the gap.

Baseline: repository bugragormus/mygent, main; Phase 3 report dated 2026-12-25 reports 34 Python tests passed, one skipped, three Swift tests passed and 35/35 soak cycles. These are reported results, not independent verification. Reconcile stale docs/KNOWN_ISSUES.md against actual code before work. Capture current commit and screenshots of all screens. Read AGENTS.md, docs/HANDOFF.md, docs/phase3/COMPLETION_REPORT.md and actual source.

## 2. Design system
Graphite + Electric Violet. Semantic tokens, not hardcoded view colors. Dark: canvas #101114, sidebar #15161A, surface #191B20, elevated #242730, border #30333C, primary text #F1F2F5, secondary #A9ADB8, muted #858995, accent #8B7CF6, on-accent #101114, success #65C998, warning #E8B65D, error #F08080. Light: canvas #F5F6F8, sidebar #ECEEF2, surface #FFFFFF, elevated #E8EAF0, border #D4D7E0, primary #191B24, secondary #505565, muted #626879, accent #5745C5, on-accent #FFFFFF, success #16734C, warning #865500, error #B42332. Verify contrast, including selected and disabled states; never rely on color alone. System appearance default; persist override.

Use SF Pro system fonts: 24/semibold workspace title, 17/semibold section, 13 regular body, 12 secondary, 11 metadata; SF Mono 11–12 for seeds, timings, hashes. Respect accessibility text sizes. Spacing scale 4, 8, 12, 16, 20, 24, 32 pt. Radius 6 controls, 8 panels, 10 preview containers. Borders 1 physical pixel where practical. No gratuitous gradients or shadows. SF Symbols with consistent weights; 16 pt navigation icons, 14 pt controls. Standard macOS focus rings, menus, tooltips, keyboard behavior. Motion 120–200ms for layout transitions only, respect Reduce Motion.

## 3. App shell
Native titlebar and traffic lights, toolbar with workspace title, project selector (only if real assignment supported), context actions, inspector toggle. NavigationSplitView or equivalent AppKit split view. Default 1440×900 pt, minimum target 1000×680 pt; test 1280×800 and 1728×1117. Sidebar 216 pt default, 180–260 resize; inspector 300 pt default, 260–360 resize, collapsible; center flexible; bottom status 28 pt. Persist widths and selection. At narrow width collapse inspector before clipping center; use scroll and sheets, never horizontal overflow of the entire window.

Sidebar groups: Workspace (Overview, Projects, Characters), Create (Image Studio, Production), Intelligence (Agent Studio, Workflows, Quality Lab, Model Hub), Library (Assets), Settings. Workflows here means definition list/detail, not node editor. Quality Lab is review browser, not new inference capability. Status strip: actual connection, queue state, active model and measured resources only when available; otherwise unavailable. Distinguish queued vs running vs reviewing vs terminal states. Never infer active GPU usage from job count.

## 4. Screen contracts
Each screen must have loading, empty, error, disconnected and populated states, keyboard focus, contextual actions and accessibility labels. Preserve selection on SSE updates. Do not reset forms when background refreshes occur.

### Overview
Compact header and real status summary; recent projects, active jobs/workflows, recent assets, engine health. Actions open relevant workspaces. No fabricated charts or counters. Empty state offers Create Project or Image Studio. Sources /system, /jobs, /workflows, /assets, /projects.

### Projects
Searchable list, selected project detail with description, assigned agents/characters and assets. Create/edit/delete with confirmation and backend semantics verified; do not imply cascade deletion without evidence. Assignment picker backed by actual API. Show project-scoped assets. Sources GET/POST /projects, PUT/DELETE /projects/{id}, GET /projects/{id}/assets, POST /projects/{id}/assignments. If assignment read/removal unavailable, document gap; do not fake persistence.

### Image Studio
Center image canvas with fit/100% zoom, actual generated preview, thumbnail filmstrip, prompt composer at bottom. Right inspector: model, supported resolution, steps, seed, generation/edit mode. Show capabilities and disable incompatible parameters. Generate submits actual job; queue and cancellation remain visible even after navigation. Edit selected asset using existing edit flow; no unsupported masks or batch features. Preserve prompt on errors. Sources /models, /jobs/generate, /jobs/{id}, /jobs/{id}/cancel, /jobs/{id}/resume, /assets/{id}/file. Verify exact request schemas in APIClient and backend before implementation.

### Production
Brief editor, character selection, shot count, workflow selection only if run API supports it. Run action validates before enqueue. Center shows shot cards or list derived from actual run records, with image previews where linked; inspector shows run ID, stage, attempts, timestamps and actual errors. Timeline only when event data supports it. Cancel and delete follow existing API and terminal-state rules. No invented percentage. Sources /workflows, /workflows/run, /workflows/{id}, cancel/delete routes.

### Agent Studio
Left searchable agent list grouped by templates/custom; center configuration form: name, description, role, system prompt, model/runtime, allowed tools, retry count, execution budget, enabled state. Validate model capabilities and permissions; show dirty state, Save/Revert, duplicate only via real create API. Right inspector shows project-scoped memory and execution history. Templates are starting points, not pretend running agents. Sources /agents CRUD, /agents/{id}/memory GET/POST, /agents/{id}/executions GET. Do not add standalone Run button unless executable endpoint exists. Never expose unrestricted tool access.

### Characters
List/grid of character profiles, selected profile editor, reference gallery, version history. Attach authorized reference images through existing endpoint, validate format/size according to backend. Show appearance and style fields, version timestamps, related assets only if queryable. Do not promise face consistency merely from attached references. Sources /characters CRUD, /characters/{id}/references, /characters/{id}/versions. No LoRA training UI.

### Model Hub
Tabs Installed, Discover, Downloads. Search HF with debounce, explicit online indicator, result architecture, license, revision, size and compatibility when known. Distinguish installed, supported, experimental, unsupported, unverified. Download confirmation includes disk requirement and license; no auto-download. Show actual stage progress (not per-byte unless implemented), cancel/resume. Sources /models, /models/status, /hub/adapters, /hub/search, /models/download, /models/downloads and cancel/resume routes. No arbitrary model execution. Preserve research-only export policy.

### Workflows
List versioned definitions, detail of typed steps and transitions, validated create form or JSON editor using actual schema. No graph canvas until Phase 5. Sources /workflow-definitions GET/POST/DELETE. Do not claim update endpoint exists; create new version only when supported. Run via Production only if definition selection is supported.

### Quality Lab
Browse assets and review records. Show five subjective assessment axes with explicit AI assessment label, measured metrics separately, actual review feedback, attempts and provenance when present. No invented scores or identity confidence. Approve or regenerate only through existing supported actions. Sources /assets/{id}/reviews, /assets/{id}/approve. Distinguish human approval from AI recommendation.

### Assets
Adaptive thumbnail grid, search/filter on actual metadata, detail inspector, preview, prompt, model, seed, provenance and reviews when available. Use lazy thumbnail loading and bounded cache. Internal and commercial export are separate actions; use backend export route for both, show denial reason; never bypass via direct file copying. Confirm deletion. Sources /assets, /assets/{id}, /file, /export, /approve, DELETE.

### Settings
General appearance and language; Engine connection and automatic startup toggle backed by actual BackendManager behavior; storage paths and resource information if supported; diagnostics and version. Never log or display token by default; Keychain remains source of secret storage. Keep manual connection recovery. No claims of bundled runtime or notarization. Use native Settings scene if compatible.

## 5. Components and architecture
Existing paths: desktop/Sources/CreatorStudioApp/{ContentView,AgentStudioView,StudioViewModel,APIClient,Models,BackendManager,KeychainStore,Localizable,CreatorStudioApp}.swift; backend/src/studio/api/app.py; backend/src/studio/workflows/schema.py. Current sidebar has nine sections; AgentStudioView and ProjectsView exist; view model exposes lists and basic actions but not all backend CRUD operations. Extend typed APIClient and state deliberately, not direct URLSession calls scattered across views.

Suggested folders DesignSystem (Theme, Typography, Spacing, Components), Shell, Features/{Overview,Projects,ImageStudio,Production,Agents,Characters,Models,Workflows,Quality,Assets,Settings}, Services, State. Preserve public interfaces where feasible. Components: WorkspaceHeader, InspectorSection, StatusLabel, EmptyState, ErrorState, AsyncActionButton, ModelPicker, AssetThumbnail, JobRow, SearchField, ConfirmationSheet, ResourceStatusBar, FormField. Each component supports light/dark, focus, accessibility and previews with clearly isolated fixture data. Avoid global singleton proliferation. MainActor UI updates, cancellable tasks, bounded image cache, targeted SSE updates. Preserve existing polling fallback. Do not block main thread on image decoding or subprocesses.

## 6. Interaction and localization
Cmd+1…9 only if mapped consistently and documented; Cmd+, Settings; Cmd+F local search; Cmd+R refresh (not regenerate); Escape dismisses sheet, not running job; Cmd+Return submits prompt only when focused and valid. Destructive actions require confirmation; no global Delete shortcut on text fields. Use native file pickers, save panels, drag/drop only for supported references. Async actions show pending state and prevent duplicate submission; cancellation confirmation when appropriate. Error banners include actionable reason and retry only if safe. Use localized strings for all user-visible labels, errors and accessibility text; test Turkish long labels, date/number formats and fallback. Never translate IDs or model names. VoiceOver logical order, keyboard-only operation, visible focus, Reduce Motion, increased contrast. No new telemetry.

## 7. Milestones and gates
P4.0 inventory: actual API schemas, endpoint-to-control matrix, screenshot baseline, known issues reconciliation, build/test baseline. P4.1 tokens and shell: theme, navigation, resizable inspector, status strip, reusable states. P4.2 creation: Image Studio, Production, Assets; real generate/edit/export/cancel smoke tests. P4.3 intelligence: Agents, Characters, Model Hub, Workflows, Quality Lab; actual CRUD and validation. P4.4 workspace: Projects, Overview, Settings, onboarding/connection recovery, localization. P4.5 polish: accessibility, resizing, performance, screenshots, regression and real end-to-end tests. Commit and push each verified milestone; continue without routine approval, stop for destructive changes, major architecture changes, large downloads or blockers.

## 8. Acceptance criteria
- All existing backend and Swift tests pass or regressions are explicitly resolved; add typed API decoding, view-state and interaction tests. Record exact commands and results.
- Every visible control maps to actual supported action or clearly disabled state; inventory all controls and evidence. No mock data in production.
- Real image generation, FLUX edit, campaign run/cancel, agent create/edit/delete, character reference/version, project create/assignment, model discovery and download lifecycle with existing approved small fixture, review display, internal/commercial export policy tested as applicable.
- Verify no scheduler overlap, cancellation races, auth bypass, license bypass or user data loss. No new large downloads. Do not claim optional model integration.
- Test dark/light/system, TR/EN, minimum and default window sizes, keyboard-only and VoiceOver. Capture screenshots for all 11 sections in both themes, plus representative empty/error states; use synthetic nonprivate content.
- Measure UI responsiveness and memory before/after under comparable workload; report actual values, not estimates. No full refresh per SSE event. No new main-thread stalls in tested interactions.
- Build release .app on target machine and smoke test startup/shutdown; distribution signing/bundling remains deferred. Report limitations.

## 9. Evidence and handoff
Create docs/phase4/{UI_INVENTORY,DESIGN_SYSTEM,API_CONTROL_MATRIX,IMPLEMENTATION_REPORT,UI_TEST_REPORT,SCREENSHOT_INDEX,REMAINING_ISSUES}.md. Keep screenshots small and free of personal content or secrets. Update docs/STATUS.md, DECISIONS.md, BENCHMARKS.md, KNOWN_ISSUES.md, HANDOFF.md with commit, test results, evidence paths and remaining work. Do not commit weights, tokens, local DBs or private assets. Stop after Phase 4; do not begin Phase 5.
