@echo off
setlocal
title Geiru - Make a Long Video
cd /d "%~dp0"
if not exist "C:\AI\Comfy-runtime-cu130\Scripts\pythonw.exe" (
    echo The H3 Python runtime could not be found.
    echo Expected: C:\AI\Comfy-runtime-cu130\Scripts\pythonw.exe
    pause
    exit /b 1
)
rem Production defaults (frames 192, dense-first 0.25, polish LoRAs, turbo 8, Sage prefer)
rem are applied from config\production_defaults.json when GEIRU_* env vars are unset.
rem Override any of: GEIRU_SPARSE_START, GEIRU_EXTRA_LORAS, GEIRU_ATTENTION_BACKEND, GEIRU_TURBO_STEPS
start "" /b "C:\AI\Comfy-runtime-cu130\Scripts\pythonw.exe" "%~dp0geiru_desktop.py"
