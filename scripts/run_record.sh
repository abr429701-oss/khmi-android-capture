#!/bin/bash
mkdir -p capture
adb shell monkey -p com.khmi.copticdictionary -c android.intent.category.LAUNCHER 1 || adb shell am start -n com.khmi.copticdictionary/.MainActivity
sleep 45
python3 scripts/drive.py record 2>&1 | tee capture/record-stdout.txt
