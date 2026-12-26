@echo off
net session >nul 2>&1 || (echo Right-click this file and choose "Run as administrator". & pause & exit /b)
cd /d "%~dp0"
py -m pip install yt-dlp
py -X utf8 -B focuslook_win.py install
pause
