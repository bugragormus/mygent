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
mkdir -p "${MACOS_DIR}" "${CONTENTS_DIR}/Resources"
cp "${ROOT}/desktop/.build/release/CreatorStudioApp" "${MACOS_DIR}/CreatorStudioApp"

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
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>CFBundleShortVersionString</key>
  <string>1.0.0-rc1</string>
  <key>CFBundleVersion</key>
  <string>1</string>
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
