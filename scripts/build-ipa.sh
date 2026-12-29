#!/bin/sh
# Builds an unsigned iOS 18 IPA of the Madeira desk.
# The web bundle is produced anywhere. Xcode (macOS) packages the IPA.
set -eu
cd "$(dirname "$0")/.."

npx vite build --config vite.ipa.config.ts
npx cap sync ios

if [ "$(uname)" != "Darwin" ]; then
  echo "Web bundle is staged for the iOS shell."
  echo "The IPA itself needs macOS and Xcode. On GitHub, run the iOS IPA action."
  exit 0
fi

if [ -f ios/App/Podfile ]; then
  (cd ios/App && pod install)
fi

rm -rf build/dd Payload Madeira18-unsigned.ipa
if [ -d ios/App/App.xcworkspace ]; then
  xcodebuild \
    -workspace ios/App/App.xcworkspace \
    -scheme App \
    -sdk iphoneos \
    -configuration Release \
    -derivedDataPath build/dd \
    CODE_SIGNING_ALLOWED=NO \
    CODE_SIGNING_REQUIRED=NO \
    CODE_SIGN_IDENTITY="" \
    IPHONEOS_DEPLOYMENT_TARGET=18.0 \
    build
else
  xcodebuild \
    -project ios/App/App.xcodeproj \
    -scheme App \
    -sdk iphoneos \
    -configuration Release \
    -derivedDataPath build/dd \
    CODE_SIGNING_ALLOWED=NO \
    CODE_SIGNING_REQUIRED=NO \
    CODE_SIGN_IDENTITY="" \
    IPHONEOS_DEPLOYMENT_TARGET=18.0 \
    build
fi

APP="$(find build/dd/Build/Products -name 'App.app' -type d | head -1)"
if [ -z "$APP" ]; then
  echo "Xcode did not produce App.app" >&2
  exit 1
fi

# Sideloaders look for a Payload/*.app whose name is the product.
mkdir -p Payload
cp -R "$APP" Payload/Madeira.app
# Drop a stale code signature so the sideloader can sign it.
rm -rf Payload/Madeira.app/_CodeSignature
/usr/libexec/PlistBuddy -c "Set :CFBundleDisplayName Madeira" Payload/Madeira.app/Info.plist || true
/usr/libexec/PlistBuddy -c "Set :MinimumOSVersion 18.0" Payload/Madeira.app/Info.plist || true
zip -qr Madeira18-unsigned.ipa Payload
rm -rf Payload
echo "Wrote Madeira18-unsigned.ipa"
