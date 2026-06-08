@echo off
REM [setupVenv.cmd] Create venv if not exists, then activate and install packages
REM Called by 01_startVenv.cmd

pushd "%~dp0.."
set "ROOT=%CD%\"
popd

call "%~dp0loadConfig.cmd"

if not exist "%ROOT%venv" (
    echo [MotionView] Creating virtual environment...
    python -m venv "%ROOT%venv"
    call "%~dp0enterVenv.cmd"
    echo [MotionView] Installing packages...
    pip install -r "%ROOT%requirements-venv-install.txt"
    echo [MotionView] Setup complete.
) else (
    call "%~dp0enterVenv.cmd"
    echo [MotionView] venv activated.
)
