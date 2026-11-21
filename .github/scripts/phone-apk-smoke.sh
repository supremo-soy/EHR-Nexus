#!/usr/bin/env bash
# Install the R8-optimized phone APK on the test emulator, launch it, and confirm it
# starts without a crash and is not debuggable. Writes the outcome to ../phone-smoke.txt.
set -u
out=../phone-smoke.txt
apk=$(ls app/build/outputs/apk/phone/*.apk 2>/dev/null | head -1)
pkg=com.example.ehrnexus
if [ -z "$apk" ]; then echo "no-apk" > "$out"; exit 1; fi
adb uninstall "$pkg" >/dev/null 2>&1 || true
adb install -r "$apk" || { echo "install-failed" > "$out"; exit 1; }
adb logcat -c
adb shell am start -W -n "$pkg/.MainActivity" || { echo "start-failed" > "$out"; exit 1; }
sleep 12
if adb logcat -d -b crash | grep -q "$pkg"; then
  adb logcat -d -b crash | grep -A20 "$pkg" | grep -v "^\s*$" | sed 's/[0-9a-f]\{8,\}/…/g' | head -40
  echo "crashed" > "$out"; exit 1
fi
if [ -z "$(adb shell pidof $pkg | tr -d '\r')" ]; then echo "not-running" > "$out"; exit 1; fi
if adb shell run-as "$pkg" true >/dev/null 2>&1; then echo "debuggable" > "$out"; exit 1; fi
size=$(stat -c %s "$apk")
echo "Phone APK launched; size ${size} bytes; not debuggable."
echo "launched" > "$out"
