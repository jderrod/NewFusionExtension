@echo off
rem NewFusionExtension dashboard + Fusion supervisor -> http://127.0.0.1:8765
cd /d "%~dp0"
py -3 scripts\start_harness.py
if errorlevel 1 pause
