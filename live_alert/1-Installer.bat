@echo off
setlocal
chcp 65001 >nul 2>nul
title LiveAlert TikTok - Installation
cd /d "%~dp0"

echo ============================================================
echo   LiveAlert TikTok - installation (une seule fois)
echo ============================================================
echo.

set "PY="
py -3 -c "import sys" >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if not defined PY (
    python -c "import sys" >nul 2>nul
    if not errorlevel 1 set "PY=python"
)

if not defined PY (
    echo [X] Python n'a pas ete trouve sur cet ordinateur.
    echo.
    echo     1. Ouvre https://www.python.org/downloads/windows/
    echo     2. Telecharge "Python 3.12" - Windows installer ^(64-bit^)
    echo     3. Au premier ecran, COCHE la case "Add python.exe to PATH"
    echo     4. Clique Install Now, puis relance ce fichier.
    echo.
    pause
    exit /b 1
)

echo [1/4] Python trouve :
%PY% -V
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [2/4] Creation de l'environnement isole .venv ...
    %PY% -m venv .venv
    if errorlevel 1 goto :fail
) else (
    echo [2/4] Environnement .venv deja present, on le reutilise.
)
echo.

echo [3/4] Installation des bibliotheques (2 a 5 minutes, sois patient) ...
".venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
".venv\Scripts\python.exe" -m pip install --quiet -r requirements.txt
if errorlevel 1 goto :fail

".venv\Scripts\python.exe" -m pip install --quiet curl_cffi
if errorlevel 1 (
    echo     [!] curl_cffi indisponible : LiveAlert utilisera requests.
) else (
    echo     [+] curl_cffi installe ^(moins de blocages TikTok^).
)
echo.

echo [4/4] Preparation de l'icone et du raccourci sur le Bureau ...
".venv\Scripts\python.exe" -c "from pathlib import Path; from livealert.icon import write_ico; write_ico(Path('livealert.ico'))"
cscript //nologo 3-Creer-les-raccourcis.vbs bureau >nul
echo.

echo ============================================================
echo   Installation terminee.
echo.
echo   1. Double-clique sur "LiveAlert TikTok" sur le Bureau
echo   2. L'icone apparait pres de l'horloge, dans les icones cachees
echo   3. Clic droit sur cette icone : "Ouvrir la liste des pseudos"
echo ============================================================
echo.

choice /C ON /N /M "Demarrer automatiquement avec Windows ? [O/N] "
if errorlevel 2 goto :skipauto
cscript //nologo 3-Creer-les-raccourcis.vbs demarrage >nul
echo Demarrage automatique active.
goto :done

:skipauto
echo Demarrage automatique non active.
echo Tu pourras l'activer plus tard avec 3-Creer-les-raccourcis.vbs

:done
echo.
pause
exit /b 0

:fail
echo.
echo [X] L'installation a echoue.
echo     Verifie ta connexion Internet, puis relance 1-Installer.bat
echo.
pause
exit /b 1
