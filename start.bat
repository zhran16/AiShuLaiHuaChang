@echo off
chcp 65001 >nul
cd /d %~dp0
taskkill /f /im pythonw.exe >nul 2>&1
start "" python\pythonw.exe app.py
