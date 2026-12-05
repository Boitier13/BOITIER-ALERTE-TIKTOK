"""L'icône discrète dans la zone de notification (icônes cachées de Windows)."""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

from livealert.icon import make_icon
from livealert.logbook import get_logger
from livealert.settings import (
    APP_TITLE,
    channels_path,
    config_path,
    log_path,
)

REFRESH_SECONDS = 30


def open_path(path: Path) -> None:
    """Ouvre un fichier avec l'application par défaut de Windows."""
    try:
        if sys.platform.startswith("win"):
            os.startfile(str(path))
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
    except Exception as exc:
        get_logger().warning(f"Impossible d'ouvrir {path} : {exc!r}")


def open_text(path: Path) -> None:
    """Ouvre un fichier texte dans le Bloc-notes (jamais dans un IDE)."""
    try:
        if sys.platform.startswith("win"):
            subprocess.Popen(["notepad.exe", str(path)])
        else:
            open_path(path)
    except Exception:
        open_path(path)


def build_icon(
    monitor,
    notifier,
    open_window=None,
    hooks: list | None = None,
    open_settings=None,
):
    """Construit l'icône (sans la lancer). ``open_window`` = rappel facultatif."""
    import pystray

    log = get_logger()
    icon_holder = {"icon": None}
    last = {"state": None, "text": None}

    def current_state() -> str:
        if monitor.is_paused:
            return "paused"
        if monitor.live_users():
            return "live"
        if len(monitor.error_users()) >= 2:
            return "error"
        return "idle"

    def refresh(force: bool = False) -> None:
        icon = icon_holder["icon"]
        if icon is None:
            return
        text = f"{APP_TITLE} : {monitor.status_line()}"[:120]
        state = current_state()
        icon_changed = state != last["state"] or force
        if not force and not icon_changed and text == last["text"]:
            return
        try:
            last["text"], last["state"] = text, state
            icon.title = text
            if icon_changed:
                icon.icon = make_icon(state)
            icon.update_menu()
        except Exception as exc:
            log.debug(f"Rafraîchissement de l'icône impossible : {exc!r}")

    # -- actions du menu --------------------------------------------------

    def on_show_window(_icon, _item) -> None:
        if open_window:
            try:
                open_window()
            except Exception as exc:
                log.warning(f"Ouverture de la fenêtre impossible : {exc!r}")

    def on_check_now(_icon, _item) -> None:
        if monitor.is_paused:
            monitor.resume()
        monitor.check_now()
        refresh()

    def on_pause(_icon, _item) -> None:
        monitor.toggle_pause()
        refresh()

    def on_test(_icon, _item) -> None:
        notifier.test()

    def on_open_channels(_icon, _item) -> None:
        path = channels_path()
        if not path.exists():
            path.write_text("", encoding="utf-8")
        open_path(path)

    def on_open_log(_icon, _item) -> None:
        open_text(log_path())

    def on_open_settings(_icon, _item) -> None:
        if open_settings:
            try:
                open_settings()
                return
            except Exception as exc:
                log.debug(f"Réglages indisponibles : {exc!r}")
        open_text(config_path())

    def on_quit(_icon, _item) -> None:
        log.info("Fermeture demandée depuis l'icône.")
        monitor.stop()
        icon = icon_holder["icon"]
        if icon is not None:
            icon.stop()

    def opener(user: str):
        def action(_icon, _item) -> None:
            try:
                webbrowser.open(f"https://www.tiktok.com/@{user}/live")
            except Exception as exc:
                log.warning(f"Impossible d'ouvrir le LIVE de @{user} : {exc!r}")

        return action

    def live_items():
        users = monitor.live_users()
        if not users:
            return [pystray.MenuItem("Personne en direct", None, enabled=False)]
        items = []
        for user, _room_id, _title in users:
            items.append(
                pystray.MenuItem(f"Ouvrir @{user}", opener(user), default=not items)
            )
        return items

    menu_items = []
    if open_window:
        menu_items.append(pystray.MenuItem("Ouvrir la fenêtre", on_show_window))
        menu_items.append(pystray.Menu.SEPARATOR)
    menu_items.extend(
        [
            pystray.MenuItem(lambda _item: monitor.status_line(), None, enabled=False),
            pystray.MenuItem("En direct", pystray.Menu(live_items)),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Vérifier maintenant", on_check_now, default=True),
            pystray.MenuItem("Ouvrir la liste des pseudos", on_open_channels),
            pystray.MenuItem("Ouvrir le journal", on_open_log),
            pystray.MenuItem(
                "Réglages…" if open_settings else "Ouvrir les réglages",
                on_open_settings,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Tester une notification", on_test),
            pystray.MenuItem(
                "Mettre en pause", on_pause, checked=lambda _item: monitor.is_paused
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quitter", on_quit),
        ]
    )

    icon = pystray.Icon(
        "livealert", make_icon(current_state()), APP_TITLE, pystray.Menu(*menu_items)
    )
    icon_holder["icon"] = icon
    last["state"] = current_state()

    if hooks is not None:
        hooks.append(refresh)

    def ticker() -> None:
        # Met à jour le texte d'état (prochain contrôle) sans rien recalculer.
        while True:
            time.sleep(REFRESH_SECONDS)
            refresh()

    threading.Thread(target=ticker, name="livealert-tray", daemon=True).start()
    return icon


def run(monitor, notifier) -> None:
    """Mode « icône seulement » : bloque jusqu'à « Quitter »."""
    log = get_logger()
    icon = build_icon(monitor, notifier)

    def setup(icon_instance) -> None:
        icon_instance.visible = True
        log.info("Icône affichée : LiveAlert est prêt.")

    icon.run(setup=setup)
