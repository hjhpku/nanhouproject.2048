@echo off
setlocal
cd /d "%~dp0"
python -I -B tools\play.py
if errorlevel 1 pause
