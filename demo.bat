@echo off
REM LinkedIn Reach Agent v2 - demo run (no keys needed).
REM Runs the full agent workflow for the first SAMPLE trend and saves
REM a draft to data\drafts.json. It NEVER posts to LinkedIn.
cd /d %~dp0backend
python -m agent.run_daily --demo
echo.
echo Next: start the backend (python -m uvicorn main:app --port 8000)
echo and the frontend (cd ..\frontend ^& npm run dev), then open http://localhost:3000
pause
