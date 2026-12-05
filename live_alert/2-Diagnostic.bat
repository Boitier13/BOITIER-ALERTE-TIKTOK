@echo off
setlocal
chcp 65001 >nul 2>nul
title LiveAlert TikTok - Diagnostic
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Lance d'abord "1-Installer.bat" ^(double-clic^).
    echo.
    pause
    exit /b 1
)

echo ============================================================
echo   1. Test de la notification Windows
echo ============================================================
".venv\Scripts\python.exe" LiveAlert.pyw --test-notify
echo.

echo ============================================================
echo   2. Verification de tes pseudos (un seul passage)
echo      Compte environ 1 seconde par pseudo : patiente.
echo ============================================================
".venv\Scripts\python.exe" LiveAlert.pyw --check %*
echo.

echo ============================================================
echo   3. Liste lue depuis channels.txt
echo ============================================================
".venv\Scripts\python.exe" LiveAlert.pyw --list
echo.
echo Le journal complet se trouve dans livealert.log
echo.
pause
