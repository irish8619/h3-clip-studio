@echo off
cd /d "D:\AI\H3 Clip Studio"
set GEIRU_SPARSE_START=
set GEIRU_EXTRA_LORAS=
set GEIRU_EXTRA_LORA=
set GEIRU_ATTENTION_BACKEND=
set GEIRU_TURBO_STEPS=
"C:\AI\Comfy-runtime-cu130\Scripts\pythonw.exe" -u "D:\AI\H3 Clip Studio\geiru_desktop.py" --queue-project "D:\AI\H3 Clip Studio\session\queue-projects\side-by-side-branch-a-geiru-1-10.json" --start-queue
