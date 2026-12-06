@echo off
setlocal
pushd "%~dp0" || goto :failed

if not exist ".venv\Scripts\python.exe" (
    py -3.15 -m venv .venv || goto :failed
)
set "STAYLOCAL_PYTHON=.venv\Scripts\python.exe"
"%STAYLOCAL_PYTHON%" -c "import sys; sys.exit('This launcher needs Python 3.15. Recreate .venv with Python 3.15.' if sys.version_info[:2] != (3, 15) else 0)" || goto :failed
"%STAYLOCAL_PYTHON%" -m pip install --only-binary=:all: -r requirements.txt || goto :failed
"%STAYLOCAL_PYTHON%" manage.py migrate || goto :failed
if not defined DEMO_OPERATOR_PASSWORD set "DEMO_OPERATOR_PASSWORD=staylocal-demo-315"
"%STAYLOCAL_PYTHON%" manage.py seed_demo --if-empty || goto :failed
"%STAYLOCAL_PYTHON%" manage.py seed_india || goto :failed

echo.
echo Open http://127.0.0.1:8000/ in your browser once the server starts.
"%STAYLOCAL_PYTHON%" manage.py runserver 127.0.0.1:8000 || goto :failed
exit /b 0

:failed
echo.
echo StayLocal could not start. See the error above.
pause
exit /b 1
