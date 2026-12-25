# Handoff — MyGent (Local AI Creator Studio)

**Updated:** 2026-12-25  
**Phase Status:** **Phase 8 (Commercial Release Preparation) COMPLETE — `v1.0.0-rc1` local DMG verified; stopping before public launch.**  
**Branch / Remote:** `main` → `https://github.com/bugragormus/mygent.git`

## Release Candidate Summary
- **RC DMG:** `dist/MyGent-1.0.0-rc1-arm64.dmg` (`1.9 MB`, SHA-256 `35c681ba4a246609e95fccfe657ea48e7a79d357a083ddbcdfbc29b962907cfd`, ad-hoc signed locally).
- **Packaging scripts:** `scripts/build_release_dmg.sh` (supports `CODESIGN_IDENTITY` + `NOTARY_PROFILE`), `desktop/MyGent.entitlements`, `scripts/package_app.sh` (`xattr -cr` fix).
- **Docs:** `docs/phase8/PRIVACY_POLICY.md`, `THIRD_PARTY_NOTICES.md`, `RELEASE_NOTES_V1.0.0-rc1.md`, `PHASE8_ACCEPTANCE_REPORT.md`.
- **External blockers before public launch:** Apple Developer ID certificate, notarization profile, clean-Mac Gatekeeper test, owner pricing/download approval, and FFmpeg LGPL/GPL bundling audit.
