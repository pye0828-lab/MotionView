@echo off
setlocal enabledelayedexpansion
REM [01_buildPyApp.cmd] Load config, activate venv, build exe with PyInstaller, then exit
cd /d %~dp0

set APP_NAME=MotionView

call scripts\loadConfig.cmd
call scripts\enterVenv.cmd

if exist dist        rmdir /S /Q dist
if exist build       rmdir /S /Q build
if exist __pycache__ rmdir /S /Q __pycache__

if not exist dist mkdir dist

REM --- Timestamp (PowerShell for locale-independent format) ---
for /f "tokens=*" %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd_HHmmss"') do set BUILD_TIME=%%i
set LOGFILE=dist\buildlog_%BUILD_TIME%.txt

REM --- Git info ---
set GIT_HASH=
set GIT_BRANCH=
set GIT_VER=

if exist .git (
    for /f "tokens=*" %%i in ('git rev-parse --short HEAD 2^>nul') do set GIT_HASH=%%i
    for /f "tokens=*" %%i in ('git rev-parse --abbrev-ref HEAD 2^>nul') do set GIT_BRANCH=%%i
    REM Most recent ver_* tag reachable from HEAD (current branch)
    git describe --tags --match "ver_*" --abbrev=0 > "%TEMP%\mv_gitver.tmp" 2>nul
    set /p GIT_VERTAG_RAW= < "%TEMP%\mv_gitver.tmp"
    del "%TEMP%\mv_gitver.tmp" 2>nul
    if defined GIT_VERTAG_RAW (
        set GIT_VER=!GIT_VERTAG_RAW:ver_=!
    ) else (
        set GIT_VER=none
    )
)
REM Transfer to %var% for use in piped blocks (pipe subprocess does not inherit delayed expansion)
set GIT_VER_DISPLAY=!GIT_VER!

REM --- PS 5.1 compatible UTF-8 writer (no BOM, real-time console output) ---
REM     StreamWriter(path, append, UTF8NoBOM) + Write-Host per line
set PS_WRITE=powershell -NoProfile -Command "$enc=New-Object System.Text.UTF8Encoding($false);$sw=New-Object System.IO.StreamWriter('%LOGFILE%',$false,$enc);try{$input|ForEach-Object{Write-Host $_;$sw.WriteLine($_)}}finally{$sw.Close()}"
set PS_APPEND=powershell -NoProfile -Command "$enc=New-Object System.Text.UTF8Encoding($false);$sw=New-Object System.IO.StreamWriter('%LOGFILE%',$true,$enc);try{$input|ForEach-Object{Write-Host $_;$sw.WriteLine($_)}}finally{$sw.Close()}"

REM --- Log header (console + file) ---
if not defined GIT_HASH (
    (
    echo Build started : %BUILD_TIME%
    echo Git Info      : Unknown ^(.git not found or git not installed^)
    echo =====================================
    ) | %PS_WRITE%
) else (
    (
    echo Build started : %BUILD_TIME%
    echo Git Info      : Hash   - %GIT_HASH%
    echo                 Branch - %GIT_BRANCH%
    echo                 Ver    - %GIT_VER_DISPLAY%
    echo =====================================
    ) | %PS_WRITE%
)

REM --- Bake version into core\_version.py (exe has no .git at runtime) ---
if not exist core mkdir core
(echo APP_VERSION_BAKED = "%GIT_VER_DISPLAY%")>core\_version.py

REM --- Remove stale spec to force regeneration with current settings ---
if exist "%APP_NAME%.spec" del "%APP_NAME%.spec"

REM --- Build (console + log simultaneously) ---
python -m PyInstaller --onedir --windowed --name "%APP_NAME%" main_MotionView.py 2>&1 | %PS_APPEND%

REM --- Copy user-facing folders alongside exe ---
if exist help  xcopy /E /I /Y help  dist\%APP_NAME%\help  > nul
if exist datas xcopy /E /I /Y datas dist\%APP_NAME%\datas > nul

REM --- Footer ---
(
echo.
echo Build complete. Check dist\%APP_NAME%\ folder.
echo Log: %LOGFILE%
echo.
) | %PS_APPEND%

goto End
:End
endlocal
