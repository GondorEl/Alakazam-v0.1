@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (echo Run setup.bat first. & pause & exit /b 1)
if not exist "teams\my-team.txt" (echo Save your Showdown export as teams\my-team.txt first. & pause & exit /b 1)
if not exist "teams\opponent.txt" (echo Save an opposing Showdown export as teams\opponent.txt first. & pause & exit /b 1)
".venv\Scripts\python.exe" -m alakazam battle --team teams\my-team.txt --opponent-team teams\opponent.txt --count 1
pause
