@echo off
cd /d "%~dp0backend"
echo Public website: http://localhost:8000/   Staff area: http://localhost:8000/admin/
where py >nul 2>nul && (py server.py) || (python server.py)
pause
