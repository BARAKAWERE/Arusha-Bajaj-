@echo off
cd /d "%~dp0"
title TZCO AI Agent
echo ==================================================
echo Starting TZCO AI Agent (Multimodal Security and IT)...
echo ==================================================

python -m pip install -r requirements.txt

echo.
echo Launching TZCO AI Agent Web UI...
python -m streamlit run app.py
pause