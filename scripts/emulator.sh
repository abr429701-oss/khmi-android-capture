#!/usr/bin/env bash
# Boot an API 34 x86_64 AVD (has ARM translation), install the released arm64 APK,
# fill its extracted-lib dir, launch, then hand over to the python driver.
set -x
MODE="${1:-probe}"
SDK="${ANDROID_HOME:-/usr/local/lib/android/sdk}"
export PATH="$SDK/platform-tools:$SDK/emulator:$SDK/cmdline-tools/latest/bin:$PATH"
export ANDROID_SDK_ROOT="$SDK"
export ANDROID_AVD_HOME="$HOME/.android/avd"
mkdir -p "$ANDROID_AVD_HOME" capture

yes | sdkmanager --sdk_root="$SDK" --licenses >/dev/null || true
sdkmanager --sdk_root="$SDK" --install 'platforms;android-34' 'system-images;android-34;google_apis;x86_64' 'emulator' 'platform-tools' >/dev/null || { echo SDKMANAGER_INSTALL_FAILED; exit 1; }

echo no | avdmanager create avd --force -n test --package 'system-images;android-34;google_apis;x86_64' --device 'pixel_6' || { echo AVD_CREATE_FAILED; exit 1; }
[ -f "$ANDROID_AVD_HOME/test.ini" ] || { echo AVD_MISSING; exit 1; }

adb kill-server || true
adb start-server
emulator -accel-check || true

emulator -avd test -no-window -no-audio -no-snapshot -no-boot-anim -no-metrics \
  -gpu swiftshader_indirect -memory 4096 -cores 2 -accel on &
EMU=$!

adb wait-for-device
BOOTED=""
for i in $(seq 1 90); do
  ST=$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')
  if [ "$ST" = "1" ]; then BOOTED=1; break; fi
  if ! kill -0 $EMU 2>/dev/null; then echo EMULATOR_DIED; break; fi
  sleep 5
done
echo "booted=$BOOTED"
[ -n "$BOOTED" ] || { adb devices -l; exit 1; }

# natural animations for the video, screen stays on, no lockscreen
adb shell settings put global window_animation_scale 1
adb shell settings put global transition_animation_scale 1
adb shell settings put global animator_duration_scale 1
adb shell settings put system screen_off_timeout 1800000
adb shell svc power stayon true
adb shell locksettings set-disabled true || true
if [ "$MODE" != "probe" ]; then
  adb shell wm size 720x1600
  adb shell wm density 280
  sleep 2
fi
adb shell wm size | tee capture/wm-size.txt
adb shell wm density | tee -a capture/wm-size.txt

adb install -r app.apk 2>&1 | tee capture/install.txt
grep -qi success capture/install.txt || { echo APK_INSTALL_FAILED; exit 1; }

adb shell getprop ro.product.cpu.abilist | tee capture/abi.txt
adb shell dumpsys package com.khmi.copticdictionary | grep -E 'primaryCpuAbi|versionName' | head -3 | tee -a capture/abi.txt

# SoLoader probes lib/x86_64 under translation and misses; put the APK's own arm64 libs in place
adb root || true
sleep 3
adb wait-for-device
APKDIR=$(adb shell 'ls -d /data/app/*/com.khmi.copticdictionary-* 2>/dev/null' | tr -d '\r' | head -1)
echo "APKDIR=$APKDIR"
mkdir -p /tmp/apklibs && unzip -o -q app.apk 'lib/arm64-v8a/*' -d /tmp/apklibs
adb shell "mkdir -p '$APKDIR/lib/arm64'"
adb push /tmp/apklibs/lib/arm64-v8a/. "$APKDIR/lib/arm64/" 2>&1 | tail -2
adb shell "chmod 755 '$APKDIR/lib/arm64'/*.so"
adb shell "restorecon -R '$APKDIR/lib'" || true

adb logcat -c || true
adb shell am start -W com.khmi.copticdictionary/.MainActivity | tee capture/am-start.txt
sleep 30
adb shell pidof com.khmi.copticdictionary | tee capture/pid.txt
python3 scripts/drive.py "$MODE"
adb shell pidof com.khmi.copticdictionary | tee capture/pid-end.txt
adb logcat -d > capture/logcat.txt || true
kill $EMU 2>/dev/null || true
