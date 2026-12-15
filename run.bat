@echo off
title Cash Flow Minimizer Server
echo ========================================================
echo  Starting Cash Flow Minimizer Platform on Python...
echo ========================================================
echo.
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" app.py
) else (
    python app.py
)
pause

