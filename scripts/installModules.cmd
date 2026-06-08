@echo off
REM [installModules.cmd] Install packages from requirements-venv-install.txt
REM Run inside venv (after enterVenv.cmd)
pushd "%~dp0.."
set "ROOT=%CD%\"
popd
pip install -r "%ROOT%requirements-venv-install.txt"
