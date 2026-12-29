#!/usr/bin/env bash
set -Eeuo pipefail

APK="FaceForge-2.29-BG-EN-ES.apk"
PKG="ru.sheriff79.faceforge"
ACTIVITY="$PKG/.MainActivity"

test -s "$APK"
adb wait-for-device

wait_for_package_manager() {
  local attempt
  for attempt in $(seq 1 60); do
    if adb shell pm list packages >/dev/null 2>&1 && adb shell service check package 2>/dev/null | grep -q found; then
      return 0
    fi
    echo "Waiting for Android PackageManager ($attempt/60)"
    sleep 5
  done
  return 1
}

if ! wait_for_package_manager; then
  echo "PackageManager unavailable; rebooting emulator once"
  adb reboot
  adb wait-for-device
  wait_for_package_manager
fi

adb logcat -c
adb install -r "$APK"
adb shell am force-stop "$PKG" || true
adb shell am start -W -n "$ACTIVITY"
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
