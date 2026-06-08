@echo off
REM [01_startVenv.cmd] Open new cmd window, create venv if needed, then activate
REM First-time setup  : creates venv + installs packages (requirements-venv-install.txt)
REM Already have venv : just activates venv
REM Daily development : run this same file to get a venv-activated cmd window
start %windir%\system32\cmd.exe /k "cd /d %~dp0 & call scripts\setupVenv.cmd"

goto End
:End
