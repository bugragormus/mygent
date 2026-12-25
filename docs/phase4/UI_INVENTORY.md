# Phase 4 — UI Inventory & Baseline Audit (P4.0)

**Baseline Commit:** `db448d2` (`main` @ `origin/main`)  
**Date:** 2026-12-25  
**Verified Baseline Tests:**
- Backend (`cd backend && uv run pytest -v`): **`34 passed, 1 skipped, 1 warning in 4.02s`**
- Swift (`cd desktop && swift test`): **`3 passed, 0 failed in 0.011s`**

## Existing Screens (Pre-Phase 4)
| # | Existing Section | Source File | Status Before Phase 4 | Target Phase 4 Workspace |
|---|---|---|---|---|
| 1 | Overview | `ContentView.swift` | Basic stat cards only | **Overview** (Workspace) |
| 2 | Projects | `AgentStudioView.swift` (`ProjectsView`) | Minimal create + list | **Projects** (Workspace) |
| 3 | Characters | `ContentView.swift` | Create + list only (no edit, refs, versions, delete) | **Characters** (Workspace) |
| 4 | Image Studio | `ContentView.swift` | Basic form + jobs + preview (no zoom/filmstrip) | **Image Studio** (Create) |
| 5 | Production | `ContentView.swift` | Brief + shots + list (no inspector/cancel/details) | **Production** (Create) |
| 6 | Agent Studio | `AgentStudioView.swift` | Read-only list (no CRUD, memory, logs) | **Agent Studio** (Intelligence) |
| 7 | *(missing)* | — | Not in UI | **Workflows** (Intelligence) |
| 8 | *(missing)* | — | Not in UI | **Quality Lab** (Intelligence) |
| 9 | Models | `ContentView.swift` | Read-only list (no HF search, downloads, status) | **Model Hub** (Intelligence) |
| 10 | Library | `ContentView.swift` | Thumbnail grid + inspector (no search/filter) | **Assets** (Library) |
| 11 | Settings | `ContentView.swift` | URL + token only (no theme, lang, BackendManager toggle) | **Settings** |

## Honest Note on Pre-Phase 4 Baseline Screenshots
Before Phase 4, the app did not ship an automated screenshot harness; P4.5 will capture screenshots of all 11 Phase 4 sections in both Dark and Light appearances using non-private synthetic content.
