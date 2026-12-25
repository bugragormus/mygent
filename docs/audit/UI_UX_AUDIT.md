# UI / UX Audit — Native macOS SwiftUI App

**Source Inspected:** `desktop/Sources/CreatorStudioApp/ContentView.swift`, `StudioViewModel.swift`, `Models.swift`, `APIClient.swift`  
**Build Verified:** `swift build -c release` → `dist/Local AI Creator Studio.app` (`1.8 MB`, `arm64`, macOS `14.0+`)

> Note: Automated UI screenshots were not captured during this read-only audit; findings below are derived from direct inspection of the SwiftUI source code and prior user testing feedback.

## 1. Screen-by-Screen Assessment
| Screen | Implemented | States (Loading / Empty / Error / Offline) | Findings & Gaps |
|---|---|---|---|
| **Overview** | Yes | Offline (`ContentUnavailableView`), Connected stat cards | Shows real disk, memory free %, worker mode, agent mode, job & asset counts. Missing: thermal state, active model memory, recent errors. |
| **Image Studio** | Yes | Disabled when offline/submitting, `ProgressView`, `Stop`/`Delete`/`Preview` | Good immediate feedback after fix. **Bug:** Model picker includes `flux2-klein-4b-q4` & `chatr-omni-2.1-mlx-4bit`, which hit the backend CLI routing bug (**Critical**). Missing: negative prompt input, progress percentage, step count bounds validation in UI. |
| **Production** | Yes | `Running…` spinner, `Stop`/`Delete` controls | Shows workflow status & retry count only. **Missing:** expanded `plan` shot list & per-shot progress/attempts display (backend stores `plan` in SQLite, `WorkflowRunRecord` in `Models.swift` doesn't decode it!). |
| **Characters** | Yes | Form + list of `[synthetic]` profiles | Missing: edit/delete character, reference image upload/picker, consent note field. |
| **Models** | Yes | List with `COMMERCIAL` / `UNKNOWN` badge | Missing: download button/progress, validation button, disk check, and installed LLM/VLM models (`Qwen3-4B`, `Qwen2.5-VL-7B`). |
| **Library** | Yes | Empty state, `LazyVGrid` thumbnails, Inspector | **Critical:** `Export PNG` ignores `commercial_status` (`ContentView.swift:433`). Also no search/filter by model, approval status, or synthetic/commercial flag; no confirmation dialog on `Delete` (**Medium**). |
| **Settings** | Yes | Loopback URL, `SecureField` token, Connect button | Token is lost on every app restart (no Keychain). No storage path picker, resource limit controls, or auto-launch backend option. |

## 2. Native macOS Conventions & Accessibility
- **Strengths:** Uses `NavigationSplitView`, `HSplitView`, `ToolbarItem`, `ContentUnavailableView`, `Form(.grouped)`, native `NSSavePanel`, dark/light system appearance support, and non-blocking `Task` calls.
- **Gaps:**
  - **[Medium]** Zero **keyboard shortcuts** (e.g., `⌘R` for refresh, `⌘↩` for generate, `⌫` for delete).
  - **[Medium]** Zero **localization** (`Localizable.xcstrings` missing; all UI copy hardcoded in English despite TR/EN readiness goal).
  - **[Medium]** Missing explicit **`.accessibilityLabel` / `.accessibilityHint`** on thumbnail cards, status indicators, and icon-only controls.
  - **[Low]** Destructive `Delete` actions execute immediately with **no confirmation alert / undo**.
  - **[Low]** `ContentView.swift` (547 LOC) combines all 7 screens in one file.
  - **[Low]** `Edit Image` hardcodes `FLUX.2 Klein 4B` and `steps: 4` with no step/seed override.
