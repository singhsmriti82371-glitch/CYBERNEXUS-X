@echo off
echo ============================================================
echo   CYBERNEXUS X - Local-First Cyber Patrolling Platform
echo ============================================================
echo.
echo [1/2] Starting FastAPI Backend on http://127.0.0.1:8000 ...
start "CYBERNEXUS X Backend" cmd /k "cd /d %~dp0backend && python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"
echo.
echo [2/2] Starting React Frontend on http://localhost:5173 ...
start "CYBERNEXUS X Frontend" cmd /k "cd /d %~dp0frontend && npm.cmd run dev"
echo.
echo Open http://localhost:5173 in your browser once both windows are ready.
echo First run tip: in frontend\ run "npm.cmd install" once before launching.
pause
