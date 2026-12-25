#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_NAME="Local AI Creator Studio"
BUNDLE_DIR="${ROOT}/dist/${APP_NAME}.app"
CONTENTS_DIR="${BUNDLE_DIR}/Contents"
MACOS_DIR="${CONTENTS_DIR}/MacOS"

echo "Building release binary..."
cd "${ROOT}/desktop"
swift build -c release

rm -rf "${BUNDLE_DIR}"
mkdir -p "${MACOS_DIR}" "${CONTENTS_DIR}/Resources/backend"
cp "${ROOT}/desktop/.build/release/CreatorStudioApp" "${MACOS_DIR}/CreatorStudioApp"
# Bundle Guided Bootstrapper components, backend source, legal notices, and macOS AppIcon
cp "${ROOT}/brand/AppIcon.icns" "${CONTENTS_DIR}/Resources/AppIcon.icns"
cp "${ROOT}/scripts/bootstrap_mygent.sh" "${CONTENTS_DIR}/Resources/bootstrap_mygent.sh"
chmod +x "${CONTENTS_DIR}/Resources/bootstrap_mygent.sh"
cp -R "${ROOT}/backend/src" "${CONTENTS_DIR}/Resources/backend/src"
cp "${ROOT}/backend/pyproject.toml" "${CONTENTS_DIR}/Resources/backend/pyproject.toml"
cp "${ROOT}/backend/uv.lock" "${CONTENTS_DIR}/Resources/backend/uv.lock"
cp "${ROOT}/docs/phase8/THIRD_PARTY_NOTICES.md" "${CONTENTS_DIR}/Resources/THIRD_PARTY_NOTICES.md"
find "${CONTENTS_DIR}/Resources/backend" -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true

cat > "${CONTENTS_DIR}/Info.plist" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleExecutable</key>
  <string>CreatorStudioApp</string>
  <key>CFBundleIdentifier</key>
  <string>local.creatorstudio.app</string>
  <key>CFBundleName</key>
  <string>MyGent</string>
  <key>CFBundleDisplayName</key>
  <string>MyGent — Local AI Creator Studio</string>
  <key>CFBundleIconFile</key>
  <string>AppIcon</string>
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>CFBundleShortVersionString</key>
  <string>1.0.0-rc2</string>
  <key>CFBundleVersion</key>
  <string>2</string>
  <key>LSMinimumSystemVersion</key>
  <string>14.0</string>
  <key>NSHighResolutionCapable</key>
  <true/>
</dict>
</plist>
EOF

# Clear Finder/xattr detritus before signing on macOS.
xattr -cr "${BUNDLE_DIR}"
# Ad-hoc signature for local execution on Apple Silicon.
# Replace "-" with your Developer ID Application identity for distribution/notarization.
codesign --force --deep --sign - "${BUNDLE_DIR}"
echo "Created local bundle: ${BUNDLE_DIR}"
