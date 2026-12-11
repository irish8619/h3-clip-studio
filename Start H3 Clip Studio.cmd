@echo off
setlocal
title H3 Clip Studio - Geiru
cd /d "%~dp0"
set "STUDIO_USER=%~dp0user"
set "CLIP_BROWSER=--auto-launch"
if /i "%~1"=="headless" set "CLIP_BROWSER="
powershell.exe -NoProfile -Command "try { $a=(Invoke-RestMethod 'http://127.0.0.1:8206/system_stats' -TimeoutSec 2).system.argv; if ($a -contains $env:STUDIO_USER) { exit 0 }; exit 2 } catch { exit 1 }"
if errorlevel 2 (
    echo Port 8206 is in use by another application.
    exit /b 2
)
if not errorlevel 1 (
    if defined CLIP_BROWSER start "" "http://127.0.0.1:8206"
    exit /b 0
)
set "HF_HUB_OFFLINE=1"
set "HF_HUB_DISABLE_TELEMETRY=1"
set "DO_NOT_TRACK=1"
set "VHS_STRICT_PATHS=1"
for /f "delims=" %%F in ('where.exe ffmpeg.exe') do if not defined VHS_FORCE_FFMPEG_PATH set "VHS_FORCE_FFMPEG_PATH=%%F"
echo Open Workflows in the sidebar and choose H3 Clip Studio - Geiru chain.
"C:\AI\Comfy-runtime-cu130\Scripts\python.exe" -u "D:\AI\ComfyUI\main.py" --listen 127.0.0.1 --port 8206 %CLIP_BROWSER% --base-directory "%~dp0." --user-directory "%STUDIO_USER%" --input-directory "%~dp0input" --output-directory "%~dp0clips" --temp-directory "%~dp0session\temp" --database-url sqlite:///:memory: --extra-model-paths-config "%~dp0extra_model_paths.yaml" --disable-api-nodes --disable-metadata --disable-comfy-compiler --reserve-vram 1.5 --disable-all-custom-nodes --whitelist-custom-nodes geiru_context_suite ComfyUI-H3-Prompt-IDE ComfyUI-KJNodes ComfyUI-VideoHelperSuite
if errorlevel 1 if defined CLIP_BROWSER pause
