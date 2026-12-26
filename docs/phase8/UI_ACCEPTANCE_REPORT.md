# V1 UI/UX Refinement & Functional Consistency Report

**Updated:** 2026-12-26  
**DMG Artifact:** `dist/MyGent-1.0.0-rc2-arm64.dmg` (`3.4M`, SHA-256 `a896a2185401e61a9a3ed51789e911768e4a48e1e11e812db2c4b7ff4f525feb`, ad-hoc local signature)

> **Audit evidence note:** No new screenshot files were attached to the request; audit findings were derived directly from inspecting the live SwiftUI and FastAPI source code. Interactive before/after visual screenshots and live VoiceOver/GUI clicking remain pending owner inspection on the rebuilt app.

## Root-Cause Functional Fixes
1. **Character reference routing (`Image Studio` + `POST /jobs/generate`):**
   - Added explicit **Mode & Character** inspector section in `ContentView.swift` (`Text-to-Image` / `Character Ref` segmented control, Character picker showing attached reference count, warning badge + one-click `Switch to FLUX.2 Klein 4B` when a T2I-only model is selected).
   - Extended `GenerateRequestBody` (`Models.swift`) and `StudioViewModel.generateImage()` to send both `character_id` and up to 4 `reference_asset_ids`, automatically routing reference-conditioned jobs to `flux2-klein-4b-q4` when needed.
   - Updated `POST /jobs/generate` (`backend/src/studio/api/app.py`) to auto-resolve `character.reference_asset_ids[:4]` whenever `character_id` is provided without explicit `reference_asset_ids` on an `image-edit` capable model.
2. **Model Hub discrepancies (`repository.py` + `ModelHubView`):**
   - Root cause: `repository.py` only seeded 7 models, omitting 4 installed models (`photoagent-ugc-reward-7b-gguf`, `seedvr2-3b`, `kokoro-82m-bf16`, `chatterbox-mtl-v3`).
   - Seeded all 4 verified installed models with accurate repo, revision, runtime, architecture, capabilities, quantization, license, and commercial status.
   - Updated `ModelHubView` header to display live counts: `installed · registered`.
3. **Backend/API connection status consistency:**
   - `OverviewWorkspaceView` now gates on `vm.isConnected && vm.systemInfo != nil` instead of `systemInfo != nil` alone.
   - `SettingsWorkspaceView` now shows a single clear `CONNECTED` / `OFFLINE` status badge with `Connect & Refresh` front-and-center.
4. **User-friendly `Runtime Setup` & `Advanced` Settings:**
   - Refactored `FirstLaunchSetupView.swift` to show 8 clean status cards (Apple Silicon, Unified Memory, Free Disk, Managed uv & Python, Local Backend, Image & LLM Tools, Audio Engine, LGPL FFmpeg) instead of raw shell output. Raw stdout is preserved inside a collapsible **Technical Details / Teknik Detaylar** `DisclosureGroup`.
   - Moved developer-specific fields (`Server URL`, raw `Session Token`, `Repository Path`, `Start/Stop Embedded Backend`, `Clear Keychain Token`) into a collapsible **Advanced (Developer) / Gelişmiş (Geliştirici)** `DisclosureGroup` in `SettingsWorkspaceView`.
   - Maintained full Turkish & English localization and Graphite Black / Electric Violet design tokens across all touched views.

## Automated Regression & Build Results
- **Backend:** `82 passed, 1 skipped, 1 warning` (`19.76s`; skip = opt-in `STUDIO_RUN_REAL_MODEL_TESTS=1`, warning = upstream `StarletteDeprecationWarning`).
- **Swift tests:** `5 passed, 0 failures` (`0.010s`).
- **Release build & DMG:** `swift build -c release` (`14.89s`), `codesign --verify --deep --strict` valid on disk, `dist/MyGent-1.0.0-rc2-arm64.dmg` (`3.4M`).
- **Note:** 2 non-fatal Swift 6 `@Sendable` closure capture warnings remain in `ContentView.swift` (`handleDroppedFileURLs`).

## Pending Owner Verification
- Install the freshly built `dist/MyGent-1.0.0-rc2-arm64.dmg`, restart any running old backend (`pkill -f "studio.api.main"`), and visually inspect all 16 workspaces in Dark/Light and TR/EN modes.
- Verify interactive drag-and-drop import, multi-file selection, `Character Ref` generation with `Mila`, window resizing (`1000×680`), keyboard navigation, and VoiceOver.
- Developer ID signing & notarization (`CODESIGN_IDENTITY`, `NOTARY_PROFILE`) and clean-Mac VM test remain external blockers.
