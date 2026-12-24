@echo off
chcp 65001 >nul
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\thai-font.ps1"
cd /d "%~dp0backend"
if exist ".venv\Scripts\python.exe" goto run
echo ยังไม่ได้ติดตั้งระบบ ทำขั้นตอนติดตั้งครั้งแรกใน README.md ก่อน
goto end
:run
".venv\Scripts\python.exe" reset_password.py
:end
echo.
echo กดปุ่มใดก็ได้เพื่อปิดหน้าต่างนี้
pause >nul
