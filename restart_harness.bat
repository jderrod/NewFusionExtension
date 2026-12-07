@echo off
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 (
  python scripts\start_harness.py --restart
) else (
  py -3 scripts\start_harness.py --restart
)
if errorlevel 1 pause
