@echo off
cd /d "%~dp0"
title TZCO AI Agent Enterprise (24/7 Autonomous & Global Edition)
echo ==================================================
echo Starting TZCO AI Agent Enterprise (24/7 Autonomous & Global Edition)...
echo ==================================================

python -m pip install -r requirements.txt
python -m playwright install chromium

echo.
echo Launching TZCO AI Agent Web UI...
python -m streamlit run app.py
pause
