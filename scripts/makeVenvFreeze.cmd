@echo off
REM [makeVenvFreeze.cmd] Overwrite requirements-venv-install.txt with current packages
REM Run inside venv (after enterVenv.cmd)
pushd "%~dp0.."
set "ROOT=%CD%\"
popd
pip freeze > "%ROOT%requirements-venv-install.txt"
echo requirements-venv-install.txt updated.
