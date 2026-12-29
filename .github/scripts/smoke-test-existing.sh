#!/usr/bin/env bash
set -Eeuo pipefail

APK="$(find existing-artifact -type f -name 'FaceForge-2.29-BG-EN-ES.apk' | head -1)"
test -n "$APK"
mkdir -p test-apk
cp "$APK" test-apk/FaceForge-2.29-BG-EN-ES.apk
APK="test-apk/FaceForge-2.29-BG-EN-ES.apk"
PKG="ru.sheriff79.faceforge"

sha256sum "$APK"
adb wait-for-device

for attempt in $(seq 1 60); do
  if adb shell pm list packages >/dev/null 2>&1 && adb shell service check package 2>/dev/null | grep -q found; then
    break
  fi
  echo "Waiting for PackageManager ($attempt/60)"
  sleep 5
done
adb shell pm list packages >/dev/null
adb logcat -c
adb install -r "$APK"
adb shell am force-stop "$PKG" || true
# Let Android resolve the launcher declared in the APK manifest.
adb shell monkey -p "$PKG" -c android.intent.category.LAUNCHER 1
sleep 30
adb logcat -d -t 8000 > faceforge-logcat.txt
if grep -E 'FATAL EXCEPTION|Process: ru\\.sheriff79\\.faceforge.*(died|crashed)|Fatal signal' faceforge-logcat.txt; then
  echo "FaceForge startup crash detected; full logcat follows"
  cat faceforge-logcat.txt
  exit 1
fi
PID="$(adb shell pidof "$PKG" | tr -d '\\r')"
if [[ -z "$PID" ]]; then
  echo "FaceForge process is not running; logcat follows"
  cat faceforge-logcat.txt
  exit 1
fi
echo "FaceForge launch smoke test passed; PID=$PID"
