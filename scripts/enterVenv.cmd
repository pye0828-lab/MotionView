@echo off
REM [enterVenv.cmd] Activate local venv
pushd "%~dp0.."
set "ROOT=%CD%\"
popd
if exist "%ROOT%venv\Scripts\activate.bat" (
    call "%ROOT%venv\Scripts\activate.bat"
) else (
    echo [WARNING] venv not found! Please run 01_startVenv.cmd first.
)
