# Phase 4.1 — UX & Functional Fixes Applied

**Date:** 2026-12-25

## Fixes Implemented in Phase 4.1
1. **Completed Project Edit Form (`PUT /projects/{id}`):**
   - Added `StudioViewModel.updateProject(id:name:description:)` and an inline **Edit Project** `InspectorSection` with **Save Changes** and **Revert** buttons inside `ProjectsWorkspaceView` (`desktop/Sources/CreatorStudioApp/Features/WorkspaceViews.swift`).
   - Draft fields synchronize cleanly on project selection via `.task(id: p.id)`.
2. **Completed Character Edit Form (`PUT /characters/{id}`):**
   - Added `StudioViewModel.updateCharacter(id:name:appearance:style:note:)` and an inline **Edit Profile** `InspectorSection` with **Name**, **Appearance**, **Style**, **Change Note**, **Save Changes**, and **Revert** inside `ContentView.swift`.
   - Saving automatically reloads the immutable `character_versions` history.
3. **Rebuilt Release Bundle:**
   - Rebuilt and ad-hoc signed `dist/Local AI Creator Studio.app` (`7.53s`) containing both edit forms.
   - Verified launch (`open -a`) succeeds cleanly.
