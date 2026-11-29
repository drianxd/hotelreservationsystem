@echo off
cd /d "%~dp0backend"
where py >nul 2>nul && (py clear_guest_data.py) || (python clear_guest_data.py)
echo.
pause
