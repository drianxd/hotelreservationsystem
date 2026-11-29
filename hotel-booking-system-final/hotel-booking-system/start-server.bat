@echo off
cd /d "%~dp0backend"
where py >nul 2>nul && (py server.py) || (python server.py)
pause
