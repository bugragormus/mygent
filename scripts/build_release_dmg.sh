#!/usr/bin/env bash
set -euo pipefail

# MyGent v1.0.0-rc1 — Release DMG Packager & Optional Developer ID Signing/Notarization
# Never invents credentials. Set CODESIGN_IDENTITY (and NOTARY_PROFILE for notarization)
# in the environment when ready to sign for public distribution.

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APP_PATH="$ROOT/dist/Local AI Creator Studio.app"
DMG_NAME="${DMG_NAME:-MyGent-1.0.0-rc2-arm64.dmg}"
DMG_OUT="$ROOT/dist/$DMG_NAME"
STAGE="$ROOT/dist/.dmg_stage"
ENTITLEMENTS="$ROOT/desktop/MyGent.entitlements"

echo "=== 1. Build Release app bundle ==="
"$ROOT/scripts/package_app.sh"
xattr -cr "$APP_PATH"

echo "=== 2. Code sign app bundle ==="
xattr -cr "$APP_PATH" || true
if command -v dot_clean >/dev/null 2>&1; then dot_clean -m "$APP_PATH" || true; fi
if [[ -n "${CODESIGN_IDENTITY:-}" ]]; then
  echo "Signing with Developer ID + Hardened Runtime: $CODESIGN_IDENTITY"
  codesign --force --deep --options runtime --timestamp \
    --entitlements "$ENTITLEMENTS" \
    --sign "$CODESIGN_IDENTITY" \
    "$APP_PATH"
else
  echo "WARNING: CODESIGN_IDENTITY not set — applying local ad-hoc signature ONLY (NOT notarized / NOT for public distribution)."
  codesign --force --deep --sign - "$APP_PATH"
fi

echo "=== 3. Verify signature ==="
codesign --verify --deep --strict --verbose=1 "$APP_PATH"

echo "=== 4. Create compressed UDZO DMG ==="
rm -rf "$STAGE" "$DMG_OUT"
mkdir -p "$STAGE"
cp -R "$APP_PATH" "$STAGE/MyGent.app"
ln -s /Applications "$STAGE/Applications"
hdiutil create -volname "MyGent" -srcfolder "$STAGE" -ov -format UDZO "$DMG_OUT"
rm -rf "$STAGE"

echo "=== 5. Optional notarization & stapling ==="
if [[ -n "${CODESIGN_IDENTITY:-}" && -n "${NOTARY_PROFILE:-}" ]]; then
  xcrun notarytool submit "$DMG_OUT" --keychain-profile "$NOTARY_PROFILE" --wait
  xcrun stapler staple "$DMG_OUT"
  xcrun stapler validate "$DMG_OUT"
else
  echo "SKIPPED: Set both CODESIGN_IDENTITY and NOTARY_PROFILE to notarize and staple."
fi

echo "=== 6. Checksum ==="
shasum -a 256 "$DMG_OUT"
ls -lh "$DMG_OUT"
echo "DMG_OK: $DMG_OUT"
