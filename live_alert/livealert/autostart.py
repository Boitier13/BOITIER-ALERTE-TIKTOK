"""Démarrage automatique avec Windows.

Aucune dépendance : on crée un raccourci dans le dossier « Démarrage » de
Windows (celui que l'Explorateur appelle `shell:startup`), à l'aide du
composant WScript.Shell fourni par Windows lui-même.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

from livealert.logbook import get_logger
from livealert.settings import APP_TITLE, app_dir, icon_ico_path

SHORTCUT_NAME = "LiveAlert TikTok.lnk"
IS_WINDOWS = sys.platform.startswith("win")


def startup_dir() -> Path:
    """Dossier « Démarrage » de l'utilisateur courant."""
    base = os.environ.get("APPDATA")
    root = Path(base) if base else Path.home() / "AppData" / "Roaming"
    return root / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"


def shortcut_path() -> Path:
    return startup_dir() / SHORTCUT_NAME


def is_enabled() -> bool:
    try:
        return shortcut_path().exists()
    except OSError:
        return False


def launch_target() -> tuple[str, str]:
    """(programme, arguments) à lancer au démarrage.

    - version .exe : l'exécutable lui-même ;
    - version Python : `pythonw.exe` (sans console) + LiveAlert.pyw.
    """
    if getattr(sys, "frozen", False):
        return sys.executable, ""
    executable = Path(sys.executable)
    pythonw = executable.with_name("pythonw.exe")
    script = Path(__file__).resolve().parents[1] / "LiveAlert.pyw"
    return str(pythonw if pythonw.exists() else executable), f'"{script}"'


def powershell() -> str | None:
    candidate = Path("C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe")
    if candidate.exists():
        return str(candidate)
    return "powershell.exe"


def _ps(text: str) -> str:
    """Chaîne PowerShell entre apostrophes, échappée."""
    return "'" + str(text).replace("'", "''") + "'"


def _run(script: str) -> bool:
    """Exécute un script PowerShell ; True si Windows a répondu sans erreur."""
    log = get_logger()
    path = Path(tempfile.gettempdir()) / "livealert_autostart.ps1"
    try:
        path.write_text(script, encoding="utf-8-sig")
    except OSError as exc:
        log.warning(f"Script de démarrage non écrit : {exc!r}")
        return False

    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if IS_WINDOWS else 0
    try:
        process = subprocess.run(
            [
                powershell() or "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(path),
            ],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            errors="replace",
            creationflags=flags,
            timeout=30,
            check=False,
        )
    except Exception as exc:
        log.warning(f"PowerShell indisponible pour le démarrage automatique : {exc!r}")
        return False

    if process.returncode != 0:
        detail = (process.stderr or "").strip().splitlines()
        log.warning(
            f"Raccourci de démarrage refusé (code {process.returncode}) : "
            f"{detail[-1] if detail else 'sans message'}"
        )
        return False
    return True


def enable() -> bool:
    """Active « Démarrer avec Windows ». True si le raccourci est créé."""
    if not IS_WINDOWS:
        return False
    target, arguments = launch_target()
    link = shortcut_path()
    try:
        link.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        get_logger().warning(f"Dossier Démarrage inaccessible : {exc!r}")
        return False

    icon = icon_ico_path()
    script = "\n".join(
        [
            "$ws = New-Object -ComObject WScript.Shell",
            f"$s = $ws.CreateShortcut({_ps(link)})",
            f"$s.TargetPath = {_ps(target)}",
            f"$s.Arguments = {_ps(arguments)}",
            f"$s.WorkingDirectory = {_ps(app_dir())}",
            f"$s.Description = {_ps(APP_TITLE)}",
            f"$s.IconLocation = {_ps(icon)}",
            "$s.Save()",
            f"if (-not (Test-Path -LiteralPath {_ps(link)})) {{ exit 3 }}",
        ]
    )
    ok = _run(script)
    get_logger().info(f"Démarrage automatique {'activé' if ok else 'non activé'}.")
    return ok


def disable() -> bool:
    """Désactive « Démarrer avec Windows »."""
    if not IS_WINDOWS:
        return False
    link = shortcut_path()
    if not link.exists():
        return True
    try:
        link.unlink()
        get_logger().info("Démarrage automatique désactivé.")
        return True
    except OSError as exc:
        get_logger().warning(f"Raccourci de démarrage non supprimé : {exc!r}")
        return False
