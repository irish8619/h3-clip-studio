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
start "" /b "C:\AI\Comfy-runtime-cu130\Scripts\pythonw.exe" "%~dp0geiru_desktop.py"
