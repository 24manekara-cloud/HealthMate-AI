@echo off
title HealthMate AI - Backend Server
echo ========================================================
echo   Starting HealthMate AI Backend on http://localhost:8000
echo ========================================================

if exist ".venv\Scripts\uvicorn.exe" (
    ".venv\Scripts\uvicorn.exe" app.main:app --reload --port 8000
) else (
    echo [ERROR] Virtual environment not found in .venv.
    echo Please run: python -m venv .venv ^&^& .venv\Scripts\pip install -r requirements.txt
    pause
)
