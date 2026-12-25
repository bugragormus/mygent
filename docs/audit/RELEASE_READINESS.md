# Distribution & Release Readiness Audit

**Artifact Inspected:** `dist/Local AI Creator Studio.app`  
**Verification Command:** `codesign -dv --verbose=2 "dist/Local AI Creator Studio.app"`  
**Result:** **NOT Ready for External Distribution** (suitable only for developer-local use on this Mac).

## 1. Current Bundle Facts (Verified)
- **Executable:** `dist/Local AI Creator Studio.app/Contents/MacOS/CreatorStudioApp` (`1,818,896 B`, Mach-O `arm64` thin)
- **Bundle Identifier:** `local.creatorstudio.app`
- **Version:** `0.1.0` (build `1`)
- **Min macOS:** `14.0`
- **Code Signature:** `Signature=adhoc`, **`TeamIdentifier=not set`**, **not notarized**, no hardened runtime / entitlements configured.
- **Contents/Resources:** Empty (no app icon `.icns`, no localization strings, no bundled Python backend).

## 2. Readiness Checklist
| Area | Status | Evidence / Gap |
|---|---|---|
| **Local `.app` build** | PASS | Built in `6.00s` via `scripts/package_app.sh` |
| **App Icon & Branding** | MISSING | `Contents/Resources/` is empty; temporary product name |
| **Embedded Backend Launch** | MISSING | User must manually run `./scripts/dev.sh` in Terminal and copy/paste token |
| **Bundled Python Runtime & Dependencies** | MISSING | Depends on host `uv`, Python `3.12`, `mflux`, `mlx-lm`, `mlx-vlm` |
| **Developer ID Code Signing** | MISSING | Ad-hoc only (`TeamIdentifier=not set`); Gatekeeper will block on other Macs |
| **Apple Notarization & Stapling** | MISSING | Requires Apple Developer Program credentials |
| **Clean-Machine Installation Test** | NOT RUN | Never tested on a clean macOS machine or separate user account |
| **First-Launch Onboarding & Model Setup** | MISSING | No setup wizard, disk check, or guided model downloader in UI |
| **License Compliance for Distribution** | PARTIAL | Installed 4 models are Apache-2.0 (`allowed`); `ChatR` is unverified (`unknown`) and must remain excluded |
| **Crash Reporting / Diagnostics Export** | MISSING | No local diagnostic bundle export (without secrets/serial) |
