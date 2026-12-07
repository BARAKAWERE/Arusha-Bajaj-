@echo off
cd /d "%~dp0"
set "STARTUP_DIR=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
set "VBS_FILE=%STARTUP_DIR%\TZCO_AI_Agent_AutoStart.vbs"

echo Set WshShell = CreateObject("WScript.Shell") > "%VBS_FILE%"
echo WshShell.Run chr(34) ^& "%~dp0start_agent.bat" ^& Chr(34), 0 >> "%VBS_FILE%"
echo Set WshShell = Nothing >> "%VBS_FILE%"

echo [SUCCESS] TZCO AI Agent configured to auto-start on Windows boot!
echo Startup launcher created at: "%VBS_FILE%"
pause
