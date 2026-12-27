@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (echo Run setup.bat first. & pause & exit /b 1)
".venv\Scripts\python.exe" -m alakazam doctor || (pause & exit /b 1)
".venv\Scripts\python.exe" -m alakazam smoke --count 1
pause
