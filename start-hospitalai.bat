
@echo off
title HospitalAI Launcher

echo Starting HospitalAI...

start "HospitalAI Backend" cmd /k "cd /d D:\HospitalAI\backend && venv\Scripts\activate && python -m uvicorn main:app --reload"

start "HospitalAI Frontend" cmd /k "cd /d D:\HospitalAI\frontend && npm run dev"

echo.
echo HospitalAI services launched!
echo Open http://localhost:5173
pause
