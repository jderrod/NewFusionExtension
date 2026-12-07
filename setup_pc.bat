@echo off
setlocal
cd /d "%~dp0"
set "NFE_SETUP_PYTHON=py -3"
where py >nul 2>&1
if errorlevel 1 set "NFE_SETUP_PYTHON=python"
if exist "offline_wheels\*.whl" (
  %NFE_SETUP_PYTHON% -m pip install --no-index --find-links offline_wheels -r requirements.txt
) else (
  %NFE_SETUP_PYTHON% -m pip install -r requirements.txt
)
if errorlevel 1 (
  echo Dependency installation failed. See docs\MOVING_TO_ANOTHER_PC.md for offline installation.
  pause
  exit /b 1
)
%NFE_SETUP_PYTHON% scripts\configure_pc.py
if errorlevel 1 (
  pause
  exit /b 1
)
echo Setup complete. Register the add-in in Fusion, then run start_harness.bat.
pause
