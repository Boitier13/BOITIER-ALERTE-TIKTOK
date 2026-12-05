"""Notification Windows (toast) avec plusieurs solutions de repli.

Ordre d'essai :
1. ``winotify`` (petite bibliothèque, clic = ouvre le LIVE) ;
2. PowerShell directement (aucune dépendance) ;
3. le journal seulement (le programme continue de fonctionner).

Chaque tentative est consignée dans ``livealert.log`` : en cas de silence,
on sait *pourquoi* Windows n'a rien affiché.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

from livealert.logbook import get_logger
from livealert.settings import APP_TITLE, Config

IS_WINDOWS = sys.platform.startswith("win")

# AppID de repli : l'identifiant du shell PowerShell, toujours autorisé à
# afficher un toast, ce qui évite d'avoir à écrire dans le registre.
PS_APP_ID = (
    r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe"
)

PS_TEMPLATE = r"""
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null
[Windows.UI.Notifications.ToastNotification, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
$Template = @'
{toast}
'@
$Xml = New-Object Windows.Data.Xml.Dom.XmlDocument
$Xml.LoadXml($Template)
$Toast = [Windows.UI.Notifications.ToastNotification]::new($Xml)
$Notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("{app_id}")
$Notifier.Show($Toast)
"""


def _xml_escape(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


def _one_line(text: str, limit: int = 160) -> str:
    flat = " ".join(str(text).split())
    return flat[:limit]


class Notifier:
    """Envoie les notifications de LIVE."""

    def __init__(self, config: Config, icon_path: Path | None = None):
        self.config = config
        self.log = get_logger()
        self.icon_path = icon_path
        self.last_result = ""
        self._winotify = None
        self.backend = self._detect_backend()

    # -- détection de l'environnement -------------------------------------

    def _detect_backend(self) -> str:
        if not IS_WINDOWS:
            return "journal (système non Windows)"
        try:
            import winotify

            self._winotify = winotify
            return "winotify"
        except Exception:
            pass
        try:
            if self._powershell():
                return "powershell"
        except Exception:
            pass
        return "journal (aucune notification disponible)"

    @staticmethod
    def _powershell() -> str | None:
        for name in ("powershell.exe", "pwsh.exe"):
            path = Path("C:/Windows/System32/WindowsPowerShell/v1.0") / name
            if path.exists():
                return str(path)
        return "powershell.exe"

    def _image(self) -> str:
        """Chemin de l'image du toast. Un .ico n'est PAS accepté : PNG only."""
        if not self.icon_path:
            return ""
        path = Path(self.icon_path)
        return str(path) if path.suffix.lower() == ".png" and path.exists() else ""

    # -- textes ------------------------------------------------------------

    def _url(self, user: str) -> str:
        return f"https://www.tiktok.com/@{user}/live"

    def _headline(self, user: str) -> str:
        return f"@{user} est en LIVE"

    def _message(self, title: str | None) -> str:
        if title:
            return _one_line(title, 110)
        return "Le direct vient de commencer. Clique pour l'ouvrir."

    # -- implémentations --------------------------------------------------

    def _send_winotify(self, headline: str, message: str, url: str | None) -> bool:
        winotify = self._winotify

        def attempt(with_icon: bool) -> None:
            kwargs = {"duration": "long"}
            if url:
                kwargs["launch"] = url
            image = self._image()
            if with_icon and image:
                kwargs["icon"] = image
            toast = winotify.Notification(
                app_id=APP_TITLE, title=_one_line(headline), msg=message, **kwargs
            )
            audio = (
                winotify.audio.Default
                if self.config.notification_sound
                else winotify.audio.Silent
            )
            toast.set_audio(audio, loop=False)
            toast.show()

        try:
            attempt(with_icon=True)
            return True
        except Exception as exc:
            # Une image refusée ne doit pas priver de l'alerte : on réessaie
            # sans logo, puis on laisse le repli PowerShell prendre le relais.
            self.log.warning(f"winotify avec image refusé ({exc!r}) : nouvel essai.")
            attempt(with_icon=False)
            return True

    def _send_powershell(self, headline: str, message: str, url: str | None) -> bool:
        launch = ""
        if url:
            launch = f'activationType="protocol" launch="{_xml_escape(url)}"'
        text = (
            "<toast "
            + launch
            + ' duration="long">'
            + '<visual><binding template="ToastGeneric">'
            + f"<text>{_xml_escape(_one_line(headline))}</text>"
            + f"<text>{_xml_escape(message)}</text>"
            + "</binding></visual>"
        )
        if not self.config.notification_sound:
            text += '<audio silent="true" />'
        text += "</toast>"

        script = PS_TEMPLATE.replace("{toast}", text).replace("{app_id}", PS_APP_ID)
        path = Path(tempfile.gettempdir()) / "livealert_toast.ps1"
        # BOM obligatoire : sinon PowerShell 5.1 lit le fichier en ANSI
        # et les accents des titres deviennent illisibles.
        path.write_text(script, encoding="utf-8-sig")

        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if IS_WINDOWS else 0
        process = subprocess.run(
            [
                self._powershell() or "powershell.exe",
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
        if process.returncode != 0:
            detail = (process.stderr or "").strip().splitlines()
            self.last_result = (
                f"PowerShell code {process.returncode} : "
                f"{detail[-1] if detail else 'sans message'}"
            )
            self.log.warning(f"Notification PowerShell en échec ({self.last_result})")
            return False
        return True

    # -- interface publique ----------------------------------------------

    def send(self, user: str, title: str | None = None) -> bool:
        """Affiche la notification d'un créateur qui passe en LIVE."""
        url = self._url(user) if self.config.open_live_on_click else None
        return self.send_text(self._headline(user), self._message(title), url)

    def send_text(self, headline: str, message: str, url: str | None = None) -> bool:
        """Notification libre (test, message d'information)."""
        for name, method in (
            ("winotify", self._send_winotify),
            ("powershell", self._send_powershell),
        ):
            if name != self.backend:
                continue
            try:
                if method(headline, message, url):
                    self.last_result = f"envoyée via {name}"
                    self.log.info(f"Notification {self.last_result} : {headline}")
                    return True
            except Exception as exc:
                self.last_result = f"{name} : {type(exc).__name__}: {exc}"
                self.log.warning(f"Notification via {name} impossible : {exc!r}")

        if self.backend.startswith("journal"):
            self.last_result = "journal seulement (pas de notification système)"
            self.log.info(f"[notification] {headline} — {message}")
            return True

        # Dernier recours : le repli PowerShell même si winotify a échoué.
        if self.backend != "powershell":
            try:
                if self._send_powershell(headline, message, url):
                    self.last_result = "envoyée via powershell (repli)"
                    self.log.info(f"Notification {self.last_result} : {headline}")
                    return True
            except Exception as exc:
                self.last_result = f"repli PowerShell : {exc!r}"
                self.log.warning(f"Repli PowerShell impossible : {exc!r}")

        self.log.warning(f"Notification NON affichée ({self.last_result})")
        return False

    def test(self) -> bool:
        """Notification de démonstration."""
        return self.send_text(
            "LiveAlert : test réussi",
            "Voilà à quoi ressemblera l'alerte quand un créateur passera en LIVE.",
            "https://www.tiktok.com/live" if self.config.open_live_on_click else None,
        )

    def diagnose(self) -> list[str]:
        """Résumé lisible de la chaîne de notification (pour le dépannage)."""
        lines = [
            f"Système          : {sys.platform}",
            f"Méthode retenue  : {self.backend}",
            f"Dernier résultat : {self.last_result or 'aucune tentative'}",
        ]
        if self._winotify is not None:
            version = getattr(self._winotify, "__version__", "?")
            lines.append(f"winotify         : version {version}")
        try:
            lines.append(f"PowerShell       : {self._powershell()}")
        except Exception:
            lines.append("PowerShell       : introuvable")
        image = self._image()
        lines.append(f"Image du toast   : {image if image else 'aucune (PNG absent)'}")
        if self.backend.startswith("journal"):
            lines.append(
                "→ Aucune notification possible : installe winotify "
                "(1-Installer.bat) ou utilise Windows."
            )
        return lines
