#!/usr/bin/env bash
# Build Script for Android (APK + AAB) and iOS (IPA) Release Packages
# Prerequisites: Flutter SDK 3.22+, Android SDK / Keystore (for Android), macOS + Xcode 15+ (for iOS)
set -euo pipefail

API_BASE_URL="${1:-https://accounting.alakkad-media.com/api/v1}"
PLATFORM="${2:-android}" # android | ios

cd "$(dirname "$0")/../apps/flutter_app"

flutter pub get
flutter test

if [[ "$PLATFORM" == "android" ]]; then
  echo "Building Android Release APK & Play Store App Bundle (AAB)..."
  flutter build apk --release --dart-define="AKKAD_API_URL=${API_BASE_URL}"
  flutter build appbundle --release --dart-define="AKKAD_API_URL=${API_BASE_URL}"
  echo "Outputs:"
  echo "  - build/app/outputs/flutter-apk/app-release.apk"
  echo "  - build/app/outputs/bundle/release/app-release.aab"
elif [[ "$PLATFORM" == "ios" ]]; then
  echo "Building iOS Release Archive (IPA)..."
  flutter build ipa --release --dart-define="AKKAD_API_URL=${API_BASE_URL}"
  echo "Output: build/ios/ipa/"
else
  echo "Usage: $0 <API_BASE_URL> [android|ios]"
  exit 1
fi
