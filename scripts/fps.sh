#!/usr/bin/env bash
# fps probe: boot with given GPU/cores/mem/size, launch app, film a scripted 25 s motion with screenrecord, count frames.
set -x
GPU="$1"; CORES="$2"; MEM="$3"; SIZE="$4"; DENS="$5"; TAG="$6"
SDK="${ANDROID_HOME:-/usr/local/lib/android/sdk}"
export PATH="$SDK/platform-tools:$SDK/emulator:$SDK/cmdline-tools/latest/bin:$PATH"
export ANDROID_SDK_ROOT="$SDK" ANDROID_AVD_HOME="$HOME/.android/avd"
mkdir -p "$ANDROID_AVD_HOME" capture
yes | sdkmanager --sdk_root="$SDK" --licenses >/dev/null || true
sdkmanager --sdk_root="$SDK" --install 'platforms;android-34' 'system-images;android-34;google_apis;x86_64' 'emulator' 'platform-tools' >/dev/null || exit 1
echo no | avdmanager create avd --force -n test --package 'system-images;android-34;google_apis;x86_64' --device 'pixel_6' || exit 1
adb start-server
nproc | tee capture/nproc.txt; free -m | tee -a capture/nproc.txt
emulator -avd test -no-window -no-audio -no-snapshot -no-boot-anim -no-metrics -gpu "$GPU" -memory "$MEM" -cores "$CORES" -accel on &
EMU=$!
adb wait-for-device
for i in $(seq 1 90); do [ "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = "1" ] && break; sleep 5; done
adb shell settings put global window_animation_scale 1
adb shell settings put global transition_animation_scale 1
adb shell settings put global animator_duration_scale 1
adb shell svc power stayon true
adb shell locksettings set-disabled true || true
adb shell wm size "$SIZE"; adb shell wm density "$DENS"; sleep 2
adb install -r app.apk | tee capture/install.txt
adb root || true; sleep 3; adb wait-for-device
APKDIR=$(adb shell 'ls -d /data/app/*/com.khmi.copticdictionary-* 2>/dev/null' | tr -d '\r' | head -1)
mkdir -p /tmp/apklibs && unzip -o -q app.apk 'lib/arm64-v8a/*' -d /tmp/apklibs
adb shell "mkdir -p '$APKDIR/lib/arm64'"; adb push /tmp/apklibs/lib/arm64-v8a/. "$APKDIR/lib/arm64/" | tail -1
adb shell "chmod 755 '$APKDIR/lib/arm64'/*.so"; adb shell "restorecon -R '$APKDIR/lib'" || true
adb shell pm grant com.khmi.copticdictionary android.permission.POST_NOTIFICATIONS || true
adb shell am start -W com.khmi.copticdictionary/.MainActivity
sleep 40
adb exec-out screencap -p > capture/before.png
adb shell "screenrecord --bit-rate 8000000 --time-limit 25 /sdcard/fps.mp4" &
RP=$!
sleep 2
W=${SIZE%x*}; H=${SIZE#*x}
for i in 1 2 3 4; do
  adb shell input tap $((W*104/1000)) $((H*57/1000))
  sleep 1.5
  adb shell input keyevent 4
  sleep 1.5
  adb shell input tap $((W*480/1000)) $((H*300/1000))
  sleep 2
  adb shell input keyevent 4
  sleep 1.2
done
wait $RP
adb pull /sdcard/fps.mp4 capture/fps-$TAG.mp4
adb exec-out screencap -p > capture/after.png
ffprobe -v error -select_streams v -count_packets -show_entries stream=width,height,nb_read_packets,duration -of default=nw=1 capture/fps-$TAG.mp4 | tee capture/fps-$TAG.txt
ffprobe -v error -select_streams v -show_entries frame=pts_time -of csv=p=0 capture/fps-$TAG.mp4 | awk 'NR>1{d=$1-p; if(d>m)m=d} {p=$1} END{print NR" frames; max gap "m" s"}' | tee -a capture/fps-$TAG.txt
kill $EMU 2>/dev/null || true
