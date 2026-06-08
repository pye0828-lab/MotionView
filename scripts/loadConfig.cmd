@echo off
REM [loadConfig.cmd] Parse 00_pyConfig.cfg from project root and set env vars
REM Sets: PYTHON_DIR, ROOT (project root path)

pushd "%~dp0.."
set "ROOT=%CD%\"
popd

set "PYTHON_DIR="

for /f "usebackq eol=# tokens=1,* delims==" %%a in ("%ROOT%00_pyConfig.cfg") do (
    if /i "%%a"=="PYTHON_DIR" set "PYTHON_DIR=%%b"
)

REM Expand environment variables in PYTHON_DIR (e.g. %USERPROFILE%)
if defined PYTHON_DIR call set "PYTHON_DIR=%PYTHON_DIR%"

if defined PYTHON_DIR (
    if not "%PYTHON_DIR%"=="" (
        set "PATH=%PYTHON_DIR%;%PYTHON_DIR%\Scripts;%PATH%"
    )
)
