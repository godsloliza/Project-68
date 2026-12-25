@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\run-module.ps1" demo start %*
if errorlevel 1 pause
