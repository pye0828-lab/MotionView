@echo off
REM [01_distClean.cmd] Remove build artifacts, cache, and venv (restore to git clone state)
cd /d %~dp0

if exist dist rmdir /S /Q dist
if exist build rmdir /S /Q build
for /d /r . %%i in (__pycache__) do if exist "%%i" rmdir /S /Q "%%i"
if exist venv rmdir /S /Q venv
if exist Output rmdir /S /Q Output
if exist core\_version.py del /Q core\_version.py
if exist MotionView.spec del /Q MotionView.spec

echo distClean done. (similar to fresh git clone)
pause
goto End
:End
