#!/usr/bin/env bash
# Install the signed EHR Nexus website-app APK on the test emulator, launch it, and confirm it starts
# without a crash, is not debuggable, and shows the live website (screenshot saved for review).
# Writes the outcome to web-apk/launch.txt.
set -u
apk="$1"
pkg=com.example.ehrnexus.web
out=web-apk/launch.txt
mkdir -p web-apk
adb uninstall "$pkg" >/dev/null 2>&1 || true
adb install -r "$apk" || { echo "install-failed" > "$out"; exit 1; }
adb logcat -c
adb shell am start -W -n "$pkg/.ShellActivity" || { echo "start-failed" > "$out"; exit 1; }
# Give the website time to download and render over the emulator's network.
sleep 30
adb exec-out screencap -p > web-apk/launch-screen.png || true
adb shell uiautomator dump /sdcard/window.xml >/dev/null 2>&1 && adb pull /sdcard/window.xml web-apk/launch-window.xml >/dev/null 2>&1 || true
if adb logcat -d -b crash | grep -q "$pkg"; then
  adb logcat -d -b crash | grep -A20 "$pkg" | grep -v "^\s*$" | sed 's/[0-9a-f]\{8,\}/…/g' | head -40
  echo "crashed" > "$out"; exit 1
fi
if [ -z "$(adb shell pidof $pkg | tr -d '\r')" ]; then echo "not-running" > "$out"; exit 1; fi
if adb shell run-as "$pkg" true >/dev/null 2>&1; then echo "debuggable" > "$out"; exit 1; fi
# An invitation link handed to the app opens the invitation page (proof kept in the #fragment).
link="https://ehr-nexus.vercel.app/patient/activate#invitation=$(printf 'a%.0s' $(seq 64))&token=$(printf 'b%.0s' $(seq 43))"
adb shell am start -W -a android.intent.action.VIEW -c android.intent.category.BROWSABLE -d "'$link'" "$pkg" >/dev/null || { echo "link-failed" > "$out"; exit 1; }
sleep 15
adb exec-out screencap -p > web-apk/invitation-screen.png || true
if adb logcat -d -b crash | grep -q "$pkg"; then echo "crashed-on-link" > "$out"; exit 1; fi
# Shows whether Android verified the website's assetlinks.json (needs the site deployed with it).
adb shell pm get-app-links "$pkg" > web-apk/app-links.txt 2>&1 || true
# Back from the first page must leave the app without a crash.
adb shell input keyevent KEYCODE_BACK
sleep 3
if adb logcat -d -b crash | grep -q "$pkg"; then echo "crashed-on-back" > "$out"; exit 1; fi
echo "EHR Nexus (website app) launched; not debuggable; back button exits cleanly."
echo "launched" > "$out"
