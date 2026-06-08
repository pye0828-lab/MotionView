@echo off
REM [01_runApp.cmd] Activate venv and run main_MotionView.py
cd /d %~dp0

call scripts\loadConfig.cmd
call scripts\enterVenv.cmd

python main_MotionView.py

pause
goto End
:End
