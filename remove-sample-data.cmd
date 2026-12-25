@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\run-module.ps1" sample remove %*
pause
