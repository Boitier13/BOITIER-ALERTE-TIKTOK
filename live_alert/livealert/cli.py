"""Point d'entrée : icône de notification, ou vérification ponctuelle."""

from __future__ import annotations

import argparse
import socket
import sys
import time
from pathlib import Path

from livealert import __version__
from livealert.detector import LiveDetector
from livealert.icon import write_ico, write_png
from livealert.logbook import get_logger, setup_logging
from livealert.monitor import Monitor
from livealert.notifier import Notifier
from livealert.settings import (
    APP_TITLE,
    app_dir,
    CHANNELS_TEMPLATE,
    agree,
    channels_path,
    config_path,
    extract_usernames,
    icon_ico_path,
    icon_png_path,
    load_channels,
    load_config,
    log_path,
    normalize_channels,
    plural,
    state_path,
)

LOCK_PORT = 50731

FRIENDLY_ERRORS = (
    ("could not resolve", "pas d'Internet, ou TikTok injoignable"),
    ("name or service not known", "pas d'Internet"),
    ("ssl", "connexion interrompue (réseau ou TikTok)"),
    ("timed out", "TikTok ne répond pas (délai dépassé)"),
    ("connection refused", "connexion refusée"),
    ("connection reset", "connexion coupée par TikTok"),
    ("http 403", "TikTok refuse la requête"),
    ("http 429", "trop de requêtes (TikTok limite)"),
)

STATUS_TEXT = {
    "live": "EN DIRECT",
    "offline": "hors ligne",
    "bloque": "BLOQUÉ par TikTok",
    "pays": "CONNEXION DEMANDÉE",
    "reseau": "ERREUR RÉSEAU",
    "erreur": "ERREUR",
}


def humanize_error(message: str, limit: int = 90) -> str:
    """Traduit une erreur technique en une phrase lisible."""
    lowered = message.lower()
    for needle, friendly in FRIENDLY_ERRORS:
        if needle in lowered:
            return friendly
    flat = " ".join(message.split())
    return flat[:limit] + ("…" if len(flat) > limit else "")


def _message_box(title: str, text: str) -> None:
    """Boîte de dialogue Windows (utile quand il n'y a pas de console)."""
    if sys.platform.startswith("win"):
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(None, text, title, 0x40)
            return
        except Exception:
            pass
    print(f"{title}\n{text}")


def _single_instance_guard():
    """Empêche de lancer deux copies (deux notifications identiques)."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind(("127.0.0.1", LOCK_PORT))
        sock.listen(1)
        return sock
    except OSError:
        try:
            sock.close()
        except OSError:
            pass
        return None


def _serve_show_requests(sock, on_show, logger) -> None:
    """Écoute le verrou : une 2e copie peut demander l'affichage de la fenêtre."""
    import threading

    def loop() -> None:
        while True:
            try:
                conn, _address = sock.accept()
            except OSError:
                return
            try:
                with conn:
                    conn.settimeout(2)
                    data = conn.recv(64)
                if data.strip().lower() == b"show":
                    logger.info("Une deuxième copie demande la fenêtre.")
                    on_show()
            except Exception as exc:
                logger.debug(f"Requête d'affichage ignorée : {exc!r}")

    threading.Thread(target=loop, name="livealert-show", daemon=True).start()


def _request_show(timeout: float = 1.5) -> bool:
    """Demande à la copie déjà lancée d'afficher sa fenêtre."""
    try:
        with socket.create_connection(
            ("127.0.0.1", LOCK_PORT), timeout=timeout
        ) as conn:
            conn.sendall(b"show")
        return True
    except OSError:
        return False


def _ensure_channels_file() -> bool:
    """Crée channels.txt au premier lancement. True si le fichier est vide."""
    path = channels_path()
    if not path.exists():
        path.write_text(CHANNELS_TEMPLATE, encoding="utf-8")
        return True
    listing = load_channels(0, path)
    return not listing.channels and not listing.ignored


def _build(config):
    detector = LiveDetector(config)
    return detector


# -- commandes ------------------------------------------------------------


def command_check(args) -> int:
    config = load_config()
    listing = load_channels(config.max_channels)
    users = listing.channels

    if args.only:
        override = normalize_channels(" ".join(args.only), config.max_channels)
        users = override.channels or users

    print()
    print(f"{APP_TITLE} {__version__} — vérification unique")
    print(f"Réglages : {config_path()}")
    print(f"Liste    : {channels_path()}")
    print()

    if not users:
        print("Aucun pseudo à vérifier.")
        print("Ouvre channels.txt et ajoute des pseudos (un par ligne),")
        print("ou lance :  python LiveAlert.pyw --add @pseudo")
        print()
        return 1

    detector = _build(config)
    notifier = Notifier(config)
    print(f"Méthode : page TikTok  |  HTTP : {detector.backend}")
    print(f"Notifications : {notifier.backend}")
    interval = config.effective_interval(len(users))
    print(
        f"Rythme en continu : 1 tour toutes les {interval} s "
        f"({plural(len(users), 'pseudo', 'pseudos')})"
    )
    print()
    print("-" * 72)

    blocked = 0
    demandes_log = 0
    live = 0
    errors = 0
    live_users = []

    for index, user in enumerate(users, start=1):
        status = detector.check(user)
        if status.ok and status.live:
            label = STATUS_TEXT["live"]
            live += 1
            live_users.append(user)
        elif status.ok:
            label = STATUS_TEXT["offline"]
        else:
            label = STATUS_TEXT.get(status.kind, STATUS_TEXT["erreur"])
            errors += 1
            blocked += 1 if status.kind == "bloque" else 0
            demandes_log += 1 if status.kind == "pays" else 0

        extra = ""
        if status.live:
            extra = f"  salle {status.room_id}"
            if status.title:
                extra += f"  « {status.title[:40]} »"
        elif not status.ok:
            extra = f"\n       -> {humanize_error(status.error or '')}"
        print(f"{index:>3}/{len(users)}  @{user:<24} {label}{extra}")

        if index < len(users):
            detector.pause_between()

    print("-" * 72)
    print(
        f"Résultat : {live} en direct, {len(users) - live - errors} hors ligne, "
        f"{plural(errors, 'erreur')}"
    )
    print()
    print("Rappel : cette commande n'envoie AUCUNE notification (c'est un test).")
    print("Les alertes arrivent quand LiveAlert tourne avec sa fenêtre ou son")
    print("icône (double-clic sur « LiveAlert TikTok »).")
    print()

    if demandes_log:
        print("TikTok demande une connexion (pays restreint ou compte privé).")
        print("Solution : place tes cookies dans live_alert/cookies.json")
        print("(voir README_FR.md, section « Si TikTok demande une connexion »).")
        print()
    if blocked:
        print("TikTok limite les requêtes depuis cette connexion (WAF).")
        print("Laisse tourner : le programme attend et réessaie tout seul.")
        print("En continu, un VPN (ou des cookies) règle généralement le problème.")
        print()
    if live_users:
        print("Lien(s) à ouvrir :")
        for user in live_users:
            print(f"  https://www.tiktok.com/@{user}/live")
        print()
        print("Lance LiveAlert.pyw pour recevoir les prochaines alertes tout seul.")
        print()
    return 0


def command_probe(args) -> int:
    config = load_config()
    detector = _build(config)
    users = normalize_channels(" ".join(args.probe), config.max_channels).channels
    if not users:
        print("Donne au moins un pseudo : --probe @pseudo")
        return 1

    for user in users:
        info = detector.probe(user)
        print()
        print(f"=== @{user} ===")
        print(f"  URL          : {info.get('url')}")
        if "erreur" in info:
            print(f"  RÉSEAU       : {humanize_error(info['erreur'])}")
            continue
        print(f"  HTTP         : {info['http']}")
        if info["redirection"]:
            print(f"  Redirection  : {info['redirection']}")
        print(f"  Taille page  : {info['taille_page']} octets")
        print(f"  Données LIVE : {'oui' if info['page_de_live'] else 'non'}")
        print(f"  Page de vérif: {'oui' if info['page_de_verification'] else 'non'}")
        print(f"  'roomId'     : {'oui' if info['roomId_dans_le_texte'] else 'non'}")
        if info["salle_lue"]:
            salle = info["salle_lue"]
            print(
                f"  Salle lue    : room_id={salle['room_id']} status={salle['status']}"
            )
        if "check_alive" in info:
            print(f"  check_alive  : {info['check_alive']}")
    print()
    print("Envoie ces lignes si tu demandes de l'aide.")
    print()
    return 0


def command_list(args) -> int:
    config = load_config()
    listing = load_channels(config.max_channels)
    print()
    print(f"{plural(len(listing.channels), 'pseudo')} dans {channels_path()} :")
    for user in listing.channels:
        print(f"  @{user}")
    if listing.truncated:
        print(
            f"\n{plural(listing.truncated, 'pseudo')} ignoré(s) : maximum "
            f"{config.max_channels}."
        )
    if listing.ignored:
        count = len(listing.ignored)
        verb = agree(count, "comprise", "comprises")
        print(f"\n{plural(count, 'ligne')} non {verb} :")
        for line in listing.ignored[:10]:
            print(f"  {line[:70]}")
    print()
    return 0


def command_add(args) -> int:
    config = load_config()
    path = channels_path()
    if not path.exists():
        path.write_text(CHANNELS_TEMPLATE, encoding="utf-8")

    existing = load_channels(config.max_channels, path).channels
    known = {user.lower() for user in existing}
    incoming = normalize_channels(" \n ".join(args.users), config.max_channels)

    added = []
    for user in incoming.channels:
        if user.lower() in known:
            continue
        if len(existing) + len(added) >= config.max_channels:
            print(f"Limite de {config.max_channels} pseudos atteinte.")
            break
        known.add(user.lower())
        added.append(user)

    if not added:
        print("Rien à ajouter (doublon ou aucun pseudo reconnu).")
        return 1

    with path.open("a", encoding="utf-8") as handle:
        handle.write("\n" + "\n".join(f"@{user}" for user in added) + "\n")

    names = ", ".join("@" + user for user in added)
    print(
        f"{plural(len(added), 'pseudo')} "
        f"{agree(len(added), 'ajouté', 'ajoutés')} : {names}"
    )
    total = len(existing) + len(added)
    print(f"Total : {total}/{config.max_channels}")
    return 0


def command_show(args) -> int:
    """Affiche les pseudos d'un fichier, sans rien modifier."""
    config = load_config()
    known = {user.lower() for user in load_channels(config.max_channels).channels}

    names: list[str] = []
    seen: set[str] = set()

    print()
    print(f"{APP_TITLE} {__version__} — lecture d'un fichier (aucune modification)")
    print()

    for name in args.show:
        source = Path(name)
        if not source.is_file():
            print(f"Fichier introuvable : {source}")
            continue
        try:
            text = source.read_text(encoding="utf-8-sig", errors="replace")
        except OSError as exc:
            print(f"Lecture impossible ({source.name}) : {exc}")
            continue

        listing = extract_usernames(text, max_channels=10_000)
        count = len(listing.channels)
        print(
            f"{source.name} ({_human_size(len(text))}) : "
            f"{plural(count, 'pseudo')} {agree(count, 'trouvé', 'trouvés')}"
        )
        for user in listing.channels:
            key = user.lower()
            if key in seen:
                continue
            seen.add(key)
            names.append(user)

    if not names:
        print()
        print("Aucun pseudo trouvé dans ce fichier.")
        print("Attendu : la page « Abonnements » copiée depuis le navigateur,")
        print("l'export de données TikTok (.json), ou une liste de pseudos.")
        print()
        return 1

    print()
    print(f"{plural(len(names), 'pseudo')} au total — rien n'a été ajouté à ta liste.")
    detector = None
    if getattr(args, "live", False):
        seconds = int(len(names) * 1.9)
        print(
            f"Vérification de qui est en direct maintenant : "
            f"environ {max(1, seconds // 60)} min (Ctrl+C pour arrêter)."
        )
        detector = _build(config)
    print()
    print("-" * 72)

    live_names: list[str] = []
    try:
        for index, user in enumerate(names, start=1):
            notes = []
            if user.lower() in known:
                notes.append("(déjà surveillé)")
            if detector is not None:
                status = detector.check(user)
                if status.ok and status.live:
                    notes.append("<<< EN DIRECT")
                    live_names.append(user)
                elif not status.ok:
                    notes.append("(réponse incertaine)")
                if index < len(names):
                    detector.pause_between()
            print(f"{index:>4}. @{user:<26} {' '.join(notes)}")
    except KeyboardInterrupt:
        print()
        print("Arrêté par toi : la liste ci-dessus reste valable.")

    print("-" * 72)
    print()

    if detector is not None:
        if live_names:
            print(f"{plural(len(live_names), 'créateur')} en direct maintenant :")
            for user in live_names:
                print(f"  @{user}   https://www.tiktok.com/@{user}/live")
            print()
            print("Ce sont les meilleurs candidats. Pour les surveiller :")
            print(f"  --add {' '.join('@' + user for user in live_names)}")
        else:
            print("Personne de cette liste n'est en direct en ce moment.")
            print(
                "(Un créateur peut faire des LIVE sans être en direct là tout de suite.)"
            )

    print("Aucun fichier n'a été modifié : à toi de choisir.")
    print("Pour ajouter une sélection : --add @nom1 @nom2")
    print("ou glisse le fichier sur 5-Ajouter-depuis-un-fichier.bat")
    print(f"(celui-ci ajoute tout, dans la limite de {config.max_channels} pseudos).")
    print()
    return 0


def command_import(args) -> int:
    config = load_config()
    path = channels_path()
    if not path.exists():
        path.write_text(CHANNELS_TEMPLATE, encoding="utf-8")

    existing = load_channels(config.max_channels, path).channels
    known = {user.lower() for user in existing}

    added: list[str] = []
    recognized = 0
    unreadable = 0
    full = False

    for name in getattr(args, "files", None) or []:
        source = Path(name)
        if not source.is_file():
            print(f"Fichier introuvable : {source}")
            continue
        try:
            text = source.read_text(encoding="utf-8-sig", errors="replace")
        except OSError as exc:
            print(f"Lecture impossible ({source.name}) : {exc}")
            continue

        listing = extract_usernames(text, max_channels=10_000)
        recognized += len(listing.channels)
        unreadable += len(listing.ignored)
        found_count = len(listing.channels)
        print(
            f"{source.name} ({_human_size(len(text))}) : "
            f"{plural(found_count, 'pseudo')} "
            f"{agree(found_count, 'reconnu', 'reconnus')}"
        )

        for user in listing.channels:
            key = user.lower()
            if key in known:
                continue
            if len(existing) + len(added) >= config.max_channels:
                full = True
                continue
            known.add(key)
            added.append(user)

    print()
    if not added:
        if full:
            print(f"La liste est déjà pleine ({config.max_channels} maximum).")
        else:
            print("Aucun nouveau pseudo à ajouter.")
            if recognized == 0:
                print("Le fichier ne contient sans doute pas de pseudos :")
                print("- page copiée depuis le navigateur (Ctrl+A puis Ctrl+C), ou")
                print("- export de données TikTok (.json), ou")
                print("- simple liste d'un pseudo par ligne.")
        return 1

    with path.open("a", encoding="utf-8") as handle:
        handle.write(
            f"\n# --- ajoutés le {time.strftime('%d/%m/%Y')} depuis un fichier ---\n"
        )
        handle.write("\n".join(f"@{user}" for user in added) + "\n")

    print(
        f"{plural(len(added), 'pseudo')} "
        f"{agree(len(added), 'ajouté', 'ajoutés')} sur {recognized} "
        f"{agree(recognized, 'reconnu', 'reconnus')}."
    )
    total = len(existing) + len(added)
    print(f"Total : {total}/{config.max_channels}")
    if full:
        print(
            f"Limite atteinte : seuls les {config.max_channels} premiers "
            "pseudos sont gardés."
        )
    if unreadable:
        print(f"({unreadable} ligne(s) du fichier ne ressemblaient pas à un pseudo.)")
    return 0


def _human_size(size: int) -> str:
    if size >= 1024 * 1024:
        return f"{size / (1024 * 1024):.1f} Mo"
    if size >= 1024:
        return f"{size / 1024:.0f} Ko"
    return f"{size} octets"


def command_selftest(args) -> int:
    """Vérifie que tout est en place (utilisé aussi pour valider le .exe)."""
    import importlib

    log = get_logger()
    lines = [
        f"{APP_TITLE} {__version__}",
        f"Exécutable gelé : {bool(getattr(sys, 'frozen', False))}",
        f"Python          : {sys.version.split()[0]}",
        f"Dossier         : {app_dir()}",
        "",
    ]
    ok = True

    required = ("tkinter", "pystray", "PIL.Image", "requests")
    optional = ("winotify", "curl_cffi", "certifi")
    for module in required + optional:
        try:
            importlib.import_module(module)
            lines.append(f"{module:<12} OK")
        except Exception as exc:
            missing = module in required
            ok = ok and not missing
            label = "MANQUANT" if missing else "absent (repli prévu)"
            lines.append(f"{module:<12} {label} : {type(exc).__name__}")

    try:
        config = load_config()
        lines.append(f"{'réglages':<12} OK ({config_path()})")
    except Exception as exc:
        ok = False
        config = None
        lines.append(f"{'réglages':<12} ÉCHEC : {exc!r}")

    try:
        _ico, png = _prepare_icons()
        lines.append(f"{'icônes':<12} OK ({png.name}, {png.stat().st_size} octets)")
    except Exception as exc:
        ok = False
        lines.append(f"{'icônes':<12} ÉCHEC : {exc!r}")

    try:
        import tkinter as tk

        root = tk.Tk()
        root.withdraw()
        root.update_idletasks()
        root.destroy()
        lines.append(f"{'fenêtre':<12} OK")
    except Exception as exc:
        ok = False
        lines.append(f"{'fenêtre':<12} ÉCHEC : {exc!r}")

    try:
        notifier = Notifier(config or Config(), icon_path=icon_png_path())
        lines.append(f"{'notification':<12} {notifier.backend}")
    except Exception as exc:
        lines.append(f"{'notification':<12} ÉCHEC : {exc!r}")

    lines.extend(["", "RÉSULTAT : OK" if ok else "RÉSULTAT : ÉCHEC"])
    report = "\n".join(lines)
    log.info(f"Auto-test : {'OK' if ok else 'ÉCHEC'}")
    try:
        (app_dir() / "selftest.txt").write_text(report + "\n", encoding="utf-8")
    except OSError as exc:
        log.warning(f"Rapport d'auto-test non écrit : {exc!r}")
    if sys.stdout is not None:
        print(report)
    return 0 if ok else 1


def command_test_notify(args) -> int:
    config = load_config()
    notifier = Notifier(config, icon_path=icon_png_path())
    for line in notifier.diagnose():
        print(line)
    print()
    ok = notifier.test()
    for line in notifier.diagnose()[-1:]:
        print(line)
    if ok:
        print("Notification envoyée : elle doit apparaître en bas à droite.")
        print("Si tu ne vois rien : Paramètres Windows > Système > Notifications,")
        print("et désactive l'« Assistance à la concentration ».")
        return 0
    print("Windows n'a pas affiché la notification. Détails dans livealert.log")
    return 1


def command_reset_state(args) -> int:
    try:
        state_path().unlink()
        print("Historique effacé : la prochaine alerte sera renvoyée.")
    except FileNotFoundError:
        print("Aucun historique à effacer.")
    except OSError as exc:
        print(f"Échec : {exc}")
        return 1
    return 0


def _prepare_icons() -> tuple[Path, Path]:
    """Génère l'icône (.ico) et l'image des toasts (.png)."""
    ico, png = icon_ico_path(), icon_png_path()
    write_ico(ico)
    write_png(png)
    return ico, png


def _start_monitor(config, notifier, hooks, logger):
    """Crée le moniteur et branche notifications + rafraîchissements d'interface."""
    detector = _build(config)
    monitor = Monitor(config, detector)

    def broadcast() -> None:
        for hook in list(hooks):
            try:
                hook()
            except Exception as exc:
                logger.debug(f"Rafraîchissement d'interface impossible : {exc!r}")

    def on_live(status) -> None:
        notifier.send(status.user, status.title)
        broadcast()

    monitor.on_live = on_live
    monitor.on_cycle = lambda _summary: broadcast()
    return monitor, detector


def _acquire_instance(logger):
    lock = _single_instance_guard()
    if lock is None:
        logger.info("LiveAlert tourne déjà : on demande la fenêtre existante.")
        if _request_show():
            return None
        _message_box(
            APP_TITLE,
            "LiveAlert tourne déjà, mais sa fenêtre ne répond pas.\n\n"
            "Ouvre le Gestionnaire des tâches (Ctrl+Maj+Échap), onglet "
            "« Détails », termine pythonw.exe, puis relance LiveAlert.",
        )
    return lock


def _check_libraries(logger) -> bool:
    try:
        import pystray  # noqa: F401
        from PIL import Image  # noqa: F401

        return True
    except Exception:
        logger.error("pystray / Pillow absents : lance 1-Installer.bat d'abord.")
        _message_box(
            APP_TITLE,
            "Les bibliothèques nécessaires ne sont pas installées.\n\n"
            "Double-clique sur « 1-Installer.bat » puis relance LiveAlert.",
        )
        return False


def command_app(args) -> int:
    """Mode normal : fenêtre de gestion + icône dans la zone de notification."""
    logger = setup_logging(log_path(), console=sys.stderr is not None)
    config = load_config()

    lock = _acquire_instance(logger)
    if lock is None:
        return 0
    if not _check_libraries(logger):
        lock.close()
        return 1

    empty = _ensure_channels_file()
    _ico, png = _prepare_icons()
    notifier = Notifier(config, icon_path=png)
    hooks: list = []
    monitor, detector = _start_monitor(config, notifier, hooks, logger)

    window = None
    try:
        from livealert import gui

        window = gui.create(monitor, notifier, config)
        hooks.append(window.notify_change)
    except Exception as exc:
        logger.warning(f"Fenêtre de gestion indisponible ({exc!r}): mode icône.")
        _message_box(
            APP_TITLE,
            "La fenêtre de gestion n'a pas pu s'ouvrir.\n\n"
            f"{type(exc).__name__} : {exc}\n\n"
            "LiveAlert démarre en mode icône : clic droit sur l'icône pour "
            "tout piloter.",
        )

    logger.info(
        f"Démarrage : {plural(len(monitor.reload_channels(force=True).channels), 'pseudo')}, "
        f"1 tour toutes les "
        f"{config.effective_interval(max(1, len(monitor.channels)))} s, "
        f"HTTP {detector.backend}, notification {notifier.backend}, "
        f"fenêtre {'oui' if window else 'non'}."
    )

    try:
        from livealert import tray

        if window is None:
            # Sans fenêtre : l'icône seule pilote l'application.
            monitor.start()
            if empty:
                notifier.send_text(
                    "LiveAlert est prêt",
                    "Ajoute tes pseudos TikTok dans le fichier qui vient de s'ouvrir.",
                )
                tray.open_path(channels_path())
            tray.run(monitor, notifier)
            return 0

        icon = tray.build_icon(
            monitor,
            notifier,
            open_window=window.show,
            hooks=hooks,
            open_settings=window.open_settings,
        )

        def quit_all() -> None:
            monitor.stop()
            try:
                icon.stop()
            except Exception:
                pass

        window.on_quit = quit_all
        _serve_show_requests(lock, window.show, logger)

        monitor.start()
        if empty:
            notifier.send_text(
                "Bienvenue dans LiveAlert",
                "Ajoute tes créateurs avec « Coller une liste… » ou le champ "
                "du bas, puis laisse faire.",
            )

        run_detached = getattr(icon, "run_detached", None)
        if callable(run_detached):
            run_detached(setup=lambda ic: setattr(ic, "visible", True))
        else:  # repli : icône dans un thread
            import threading

            threading.Thread(
                target=icon.run,
                kwargs={"setup": lambda ic: setattr(ic, "visible", True)},
                daemon=True,
            ).start()

        window.mainloop()
    except KeyboardInterrupt:
        monitor.stop()
    except Exception as exc:
        logger.error(f"Erreur de l'interface : {exc!r}", exc_info=True)
        monitor.stop()
        _message_box(APP_TITLE, f"Erreur au démarrage :\n{exc}\n\nVoir livealert.log")
        return 1
    finally:
        try:
            monitor.stop()
        except Exception:
            pass
        lock.close()
    return 0


def command_tray(args) -> int:
    """Mode « icône seulement » (sans fenêtre)."""
    logger = setup_logging(log_path(), console=sys.stderr is not None)
    config = load_config()

    lock = _acquire_instance(logger)
    if lock is None:
        return 0
    if not _check_libraries(logger):
        lock.close()
        return 1

    empty = _ensure_channels_file()
    _ico, png = _prepare_icons()
    notifier = Notifier(config, icon_path=png)
    hooks: list = []
    monitor, detector = _start_monitor(config, notifier, hooks, logger)

    logger.info(
        f"Démarrage (icône) : "
        f"{plural(len(monitor.reload_channels(force=True).channels), 'pseudo')}, "
        f"1 tour toutes les "
        f"{config.effective_interval(max(1, len(monitor.channels)))} s, "
        f"HTTP {detector.backend}, notification {notifier.backend}."
    )

    try:
        from livealert.tray import open_path, run

        _serve_show_requests(
            lock,
            lambda: notifier.send_text(
                "LiveAlert tourne déjà",
                "Clic droit sur l'icône près de l'horloge pour tout piloter.",
            ),
            logger,
        )
        monitor.start()
        if empty:
            notifier.send_text(
                "LiveAlert est prêt",
                "Ajoute tes pseudos TikTok dans le fichier qui vient de s'ouvrir.",
            )
            open_path(channels_path())
        run(monitor, notifier)
    except KeyboardInterrupt:
        monitor.stop()
    except Exception as exc:
        logger.error(f"Erreur de l'interface : {exc!r}", exc_info=True)
        monitor.stop()
        _message_box(APP_TITLE, f"Erreur au démarrage :\n{exc}\n\nVoir livealert.log")
        return 1
    finally:
        lock.close()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="LiveAlert",
        description=(
            "Surveille des pseudos TikTok et prévient par notification Windows "
            "quand ils passent en LIVE. Sans argument : démarre l'icône."
        ),
        formatter_class=argparse.RawTextHelpFormatter,
    )
    parser.add_argument(
        "--check", action="store_true", help="vérifie une fois et affiche le résultat"
    )
    parser.add_argument(
        "--only",
        nargs="+",
        metavar="PSEUDO",
        help="avec --check : limite aux pseudos donnés",
    )
    parser.add_argument(
        "--list", action="store_true", help="affiche la liste des pseudos lus"
    )
    parser.add_argument(
        "--probe",
        nargs="+",
        metavar="PSEUDO",
        help="diagnostic détaillé de la réponse de TikTok pour un pseudo",
    )
    parser.add_argument(
        "--add",
        nargs="+",
        metavar="PSEUDO",
        dest="users",
        help="ajoute des pseudos à channels.txt",
    )
    parser.add_argument(
        "--show",
        nargs="+",
        metavar="FICHIER",
        help="affiche les pseudos d'un fichier sans rien modifier",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="avec --show : vérifie qui est en direct en ce moment",
    )
    parser.add_argument(
        "--import",
        nargs="+",
        metavar="FICHIER",
        dest="files",
        help=(
            "ajoute les pseudos trouvés dans un ou plusieurs fichiers\n"
            "(page copiée, export JSON de TikTok, liste en texte)"
        ),
    )
    parser.add_argument(
        "--tray",
        action="store_true",
        help="démarre sans fenêtre, avec seulement l'icône près de l'horloge",
    )
    parser.add_argument(
        "--test-notify", action="store_true", help="envoie une notification de test"
    )
    parser.add_argument(
        "--reset-state",
        action="store_true",
        help="oublie l'historique des LIVE déjà signalés",
    )
    parser.add_argument(
        "--selftest",
        action="store_true",
        help="vérifie l'installation et écrit selftest.txt",
    )
    parser.add_argument("--version", action="store_true", help="affiche la version")
    return parser


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    args = parser.parse_args(argv)

    # Console Windows : éviter les erreurs d'encodage sur les accents.
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    setup_logging(log_path(), console=False)

    if args.version:
        if sys.stdout is not None:
            print(f"{APP_TITLE} {__version__}")
        return 0
    if args.selftest:
        return command_selftest(args)
    if args.check or args.only:
        return command_check(args)
    if args.list:
        return command_list(args)
    if args.probe:
        return command_probe(args)
    if args.users:
        return command_add(args)
    if args.files:
        return command_import(args)
    if args.show:
        return command_show(args)
    if args.test_notify:
        return command_test_notify(args)
    if args.reset_state:
        return command_reset_state(args)
    if getattr(args, "tray", False):
        return command_tray(args)
    return command_app(args)
