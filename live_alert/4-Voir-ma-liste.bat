@echo off
setlocal
chcp 65001 >nul 2>nul
title LiveAlert TikTok - Voir ma liste de createurs
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Lance d'abord "1-Installer.bat" ^(double-clic^).
    echo.
    pause
    exit /b 1
)

if "%~1"=="" (
    echo ============================================================
    echo   Voir la liste de mes createurs
    echo ============================================================
    echo.
    echo   Mode d'emploi : glisse-depose ton fichier SUR ce fichier
    echo   ^(tu peux en deposer plusieurs d'un coup^).
    echo.
    echo   Fichiers acceptes :
    echo     - la page "Abonnements" copiee dans un fichier texte
    echo       ^(Ctrl+A puis Ctrl+C sur la page, collage dans le Bloc-notes^)
    echo     - l'export de donnees TikTok ^(.json^)
    echo     - une simple liste : un pseudo par ligne
    echo.
    echo   Rien n'est modifie : tu verras juste les noms, a toi de choisir
    echo   lesquels ajouter ensuite.
    echo.
    echo   S'il ne se passe rien, c'est que Windows n'autorise pas le
    echo   glisser-deposer sur les .bat : utilise alors 5-Ajouter-depuis-
    echo   un-fichier.bat ou ouvre channels.txt depuis le menu de l'icone.
    echo.
    pause
    exit /b 1
)

echo Fichier^s recu^s^:
for %%F in (%*) do echo   - %%~nxF
echo.
choice /C ON /N /M "Verifier aussi qui est en direct en ce moment ? (plus long) [O/N] "
if errorlevel 2 goto :sanslive

echo.
echo Verification en cours, patience...
echo.
".venv\Scripts\python.exe" LiveAlert.pyw --show %* --live
goto :fin

:sanslive
echo.
".venv\Scripts\python.exe" LiveAlert.pyw --show %*

:fin
echo.
echo Rappel : rien n'a ete modifie. Pour ajouter une selection :
echo   - le plus simple : ouvre channels.txt par le menu de l'icone
echo   - ou glisse le fichier sur 5-Ajouter-depuis-un-fichier.bat
echo.
pause
