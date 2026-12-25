# Phase 8 — Commercial Release Preparation Acceptance Report

## Status: **Release Candidate Ready (`v1.0.0-rc1`, Local Ad-Hoc Signed) — Stopped Before Public Launch**

### Completed & Verified Deliverables
- **Release Packaging Script:** [build_release_dmg.sh](file:///Users/bugragormus/Desktop/business/mygent/scripts/build_release_dmg.sh) + [MyGent.entitlements](file:///Users/bugragormus/Desktop/business/mygent/desktop/MyGent.entitlements) + `xattr -cr` fix in [package_app.sh](file:///Users/bugragormus/Desktop/business/mygent/scripts/package_app.sh).
- **Local RC DMG Built & Verified:**
  - File: `dist/MyGent-1.0.0-rc1-arm64.dmg` (`1.9 MB`, gitignored)
  - SHA-256: `35c681ba4a246609e95fccfe657ea48e7a79d357a083ddbcdfbc29b962907cfd`
  - Signature check: `codesign --verify --deep --strict` → **`valid on disk`** (ad-hoc local signature; **not** notarized).
- **Legal & User Documentation:**
  - [PRIVACY_POLICY.md](file:///Users/bugragormus/Desktop/business/mygent/docs/phase8/PRIVACY_POLICY.md)
  - [THIRD_PARTY_NOTICES.md](file:///Users/bugragormus/Desktop/business/mygent/docs/phase8/THIRD_PARTY_NOTICES.md)
  - [RELEASE_NOTES_V1.0.0-rc1.md](file:///Users/bugragormus/Desktop/business/mygent/docs/phase8/RELEASE_NOTES_V1.0.0-rc1.md)
- **Preserved Baseline:** `10/10` local models verified · Backend `79 passed, 1 skipped, 1 warning` · Swift `5 passed, 0 failed` · `49.92 GiB` free disk.

### External Blockers Requiring Owner Action Before Public Launch
1. **Apple Developer ID Application Certificate (`CODESIGN_IDENTITY`):** Required for Developer ID signing & hardened runtime (no credentials invented).
2. **Apple Notarization Profile (`NOTARY_PROFILE`):** Required for `xcrun notarytool submit` + `xcrun stapler staple`.
3. **Clean-Mac Gatekeeper Verification:** Install and launch the notarized `.dmg` on a clean non-developer macOS arm64 machine.
4. **Pricing, Payments & Public Hosting:** Explicitly unpublished until owner approval.
5. **Interactive Owner Review:** Visual/listening acceptance of Phases 6.5B, 6.7E, and 6.8 local review packs + VoiceOver check.
6. **FFmpeg Distribution Audit:** Verify LGPL/GPL build flags before ever bundling an `ffmpeg` binary inside the `.dmg` (currently uses system/Homebrew FFmpeg).

**Stopping cleanly before public launch.**
