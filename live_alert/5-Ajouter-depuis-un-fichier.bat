@echo off
setlocal
chcp 65001 >nul 2>nul
title LiveAlert TikTok - Ajouter des pseudos depuis un fichier
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Lance d'abord "1-Installer.bat" ^(double-clic^).
    echo.
    pause
    exit /b 1
)

if "%~1"=="" (
    echo ============================================================
    echo   Ajouter des pseudos a partir d'un fichier
    echo ============================================================
    echo.
    echo   Mode d'emploi : glisse-depose ton fichier SUR ce fichier
    echo   (tu peux en deposer plusieurs d'un coup).
    echo.
    echo   Fichiers acceptes :
    echo     - une page TikTok copiee dans un fichier texte
    echo       ^(Ctrl+A puis Ctrl+C sur la page, collage dans le Bloc-notes^)
    echo     - l'export de donnees TikTok ^(.json^)
    echo     - une simple liste : un pseudo par ligne
    echo.
    echo   S'il ne se passe rien, c'est que Windows n'autorise pas le
    echo   glisser-deposer sur les .bat : ouvre alors channels.txt
    echo   avec le menu de l'icone et colle ta liste dedans.
    echo.
    pause
    exit /b 1
)

echo Fichier^s recu^s^:
for %%F in (%*) do echo   - %%~nxF
echo.
echo Analyse en cours...

".venv\Scripts\python.exe" LiveAlert.pyw --import %*
if errorlevel 1 (
    echo.
    echo Rien n'a ete ajoute. Voir les explications ci-dessus.
    echo.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo   Liste des pseudos surveilles
echo ============================================================
".venv\Scripts\python.exe" LiveAlert.pyw --list
echo.
echo Rappel : menu de l'icone ^> "Verifier maintenant" pour tester tout de suite.
echo.
pause
