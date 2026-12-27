@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1 || (echo Install Python 3.12 from python.org and enable the Python launcher. & goto fail)
where node >nul 2>&1 || (echo Install Node.js 22 or newer from nodejs.org. & goto fail)
where git >nul 2>&1 || (echo Install Git from git-scm.com. & goto fail)
node -e "if (Number(process.versions.node.split('.')[0]) >= 22) process.exit(0); else process.exit(1)" || goto fail
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv || goto fail
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
if not exist "pokemon-showdown\.git" (
  git clone https://github.com/smogon/pokemon-showdown.git pokemon-showdown || goto fail
)
pushd pokemon-showdown
call npm install || (popd & goto fail)
popd
".venv\Scripts\python.exe" configure_server.py || goto fail
".venv\Scripts\python.exe" -m unittest discover -s tests -v || goto fail
echo Setup finished. Open start-server.bat, then run-alakazam.bat.
pause
exit /b 0
:fail
echo Setup failed. Copy the error above for troubleshooting.
pause
exit /b 1
