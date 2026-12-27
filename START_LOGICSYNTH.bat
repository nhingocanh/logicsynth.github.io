@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" if exist "frontend\dist\index.html" goto offline
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start.ps1"
goto end
:offline
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\run.ps1"
:end
pause
