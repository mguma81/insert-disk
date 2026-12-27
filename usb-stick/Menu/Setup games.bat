@echo off
chcp 65001 >nul
python "%~dp0setup_games.py" "%~dp0.."
pause
