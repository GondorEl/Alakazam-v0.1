@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (echo Run setup.bat first. & pause & exit /b 1)
".venv\Scripts\python.exe" configure_server.py || (pause & exit /b 1)
cd pokemon-showdown
node pokemon-showdown start --no-security
pause
