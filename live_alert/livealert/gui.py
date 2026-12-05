"""Fenêtre de gestion de LiveAlert (Tkinter, fourni avec Python).

Tout ce qui est fastidieux à faire à la main est ici : ajouter/supprimer des
pseudos, coller une liste entière, voir qui est en direct, mettre en pause,
tester la notification. Le fichier ``channels.txt`` reste la référence, mais
on n'a plus besoin de l'ouvrir.

La fenêtre ne fait aucun appel réseau : c'est le moniteur (thread séparé) qui
travaille. On se contente de lire son état (``monitor.snapshot()``).
"""

from __future__ import annotations

import queue
import sys
import time
import webbrowser
from pathlib import Path

from livealert import autostart
from livealert.logbook import get_logger
from livealert.settings import (
    APP_TITLE,
    extract_usernames,
    icon_ico_path,
    log_path,
    plural,
    save_channel_names,
    save_config,
)

REFRESH_MS = 900

COLOR_LIVE = "#c62828"
COLOR_ERROR = "#d2691e"
COLOR_IDLE = "#666666"


def merge_channels(
    current: list[str], incoming: list[str], maximum: int
) -> tuple[list[str], int, bool]:
    """Ajoute ``incoming`` à ``current`` sans doublon ni dépassement.

    Renvoie (noms retenus, nombre de doublons, limite atteinte).
    Isolé de Tkinter pour rester testable sans affichage.
    """

    def key_of(name: str) -> str:
        return name.strip().lstrip("@").strip().lower()

    known = {key_of(user) for user in current}
    known.discard("")
    added: list[str] = []
    duplicates = 0
    full = False

    for name in incoming:
        clean = name.strip().lstrip("@").strip()
        key = key_of(clean)
        if not key:
            continue
        if key in known:
            duplicates += 1
            continue
        if len(current) + len(added) >= maximum:
            full = True
            break
        known.add(key)
        added.append(clean)
    return added, duplicates, full


def age_text(seconds: float) -> str:
    """« à l'instant », « il y a 4 min », « il y a 2 h 10 »."""
    seconds = max(0, int(seconds))
    if seconds < 45:
        return "à l'instant"
    minutes = seconds // 60
    if minutes < 1:
        return "il y a moins d'une minute"
    if minutes < 60:
        return f"il y a {minutes} min"
    hours, rest = divmod(minutes, 60)
    if rest < 5:
        return f"il y a {hours} h"
    return f"il y a {hours} h {rest:02d}"


def describe_row(row: dict, now: float, stale_after: float) -> tuple[str, str, str]:
    """État, détail et couleur d'une ligne, avec l'âge du dernier contrôle.

    Un état vieux (application restée ouverte, tour long, TikTok qui ne
    répond plus) ne doit jamais être présenté comme l'état *actuel* : c'est
    ce qui faisait croire que la fenêtre « restait bloquée sur le passé ».
    """
    checked = row.get("checked_at")
    age = None if checked is None else max(0.0, now - float(checked))
    fresh = age is not None and age <= stale_after
    errors = int(row.get("errors") or 0)
    problem = (row.get("last_error") or "").split(":", 1)[-1].strip()

    if row.get("live"):
        detail = f"salle {row.get('room_id') or '?'}"
        if age is not None:
            detail += f" · vérifié {age_text(age)}"
        if fresh:
            return ("EN DIRECT", detail, "live")
        if errors:
            reason = "TikTok ne répond pas"
        elif age is None:
            reason = "pas encore revérifié"
        else:
            reason = "contrôle en retard"
        return ("à re-vérifier", f"{detail} — {reason}", "stale")

    if age is None:
        if errors:
            return ("pas de réponse", problem[:70], "error")
        return ("en attente", "pas encore vérifié", "idle")

    if errors:
        detail = f"{problem} · dernier contrôle {age_text(age)}" if problem else problem
        return ("pas de réponse", detail[:80] or "TikTok ne répond pas", "error")

    if not fresh:
        return ("à re-vérifier", f"dernier contrôle {age_text(age)}", "stale")

    return ("hors ligne", f"vérifié {age_text(age)}", "idle")


def _probe_verdict(info: dict) -> str:
    """Ce que LiveAlert conclut du diagnostic, en une phrase."""
    if info.get("erreur"):
        return "aucun état inventé : on réessaiera au tour suivant"
    if info.get("page_de_verification") or (info.get("taille_page") or 0) < 30_000:
        return (
            "TikTok refuse la requête (page de contrôle) : "
            "LiveAlert ne dit donc ni « hors ligne » ni « en direct »"
        )
    if info.get("salle_lue"):
        return "la page contient la salle du créateur, verdict fiable"
    if info.get("page_de_live"):
        return "fiche complète reçue : « hors ligne » est fiable"
    return "page incomplète : aucun état inventé"


def format_removal_question(names: list[str]) -> str:
    """Question de confirmation, lisible même pour une longue sélection."""
    count = len(names)
    if count <= 6:
        return "Ne plus surveiller : " + ", ".join(f"@{n}" for n in names) + " ?"
    preview = ", ".join(f"@{n}" for n in names[:6])
    return (
        f"Ne plus surveiller ces {count} créateurs ?\n\n"
        f"{preview}, et {count - 6} autres.\n\n"
        "Ta liste sera réécrite sans eux (tu pourras les remettre plus tard)."
    )


class Window:
    """Fenêtre principale. Créer l'objet construit l'interface."""

    def __init__(self, monitor, notifier, config, on_quit=None):
        import tkinter as tk
        from tkinter import messagebox, ttk

        self.tk = tk
        self.ttk = ttk
        self.messagebox = messagebox
        self.monitor = monitor
        self.notifier = notifier
        self.config = config
        self.on_quit = on_quit
        self.log = get_logger()

        self._items: dict[str, str] = {}
        self._order: list[str] = []
        self._queue: queue.Queue = queue.Queue()
        self._closed_hint_shown = False
        self._closing = False
        self._settings_win = None
        self._diag_win = None
        self._diag_text = None
        self._diag_pending: dict = {}

        self.root = tk.Tk()
        self.root.title(f"{APP_TITLE} — gestion")
        self.root.geometry("760x520")
        self.root.minsize(600, 420)
        try:
            if icon_ico_path().exists():
                self.root.iconbitmap(str(icon_ico_path()))
        except Exception:
            pass

        self._build()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(REFRESH_MS, self._pump)

    # -- construction de l'interface --------------------------------------

    def _build(self) -> None:
        tk, ttk = self.tk, self.ttk
        root = self.root

        # Bandeau d'état + actions générales
        top = ttk.Frame(root, padding=(10, 8, 10, 4))
        top.pack(fill="x")
        self.status_var = tk.StringVar(value="Démarrage…")
        ttk.Label(
            top, textvariable=self.status_var, font=("Segoe UI", 10, "bold")
        ).pack(side="left")

        self.pause_button = ttk.Button(
            top, text="Mettre en pause", command=self._toggle_pause
        )
        self.pause_button.pack(side="right")
        ttk.Button(top, text="Vérifier maintenant", command=self._check_now).pack(
            side="right", padx=6
        )
        ttk.Button(top, text="Tester la notification", command=self._test_notify).pack(
            side="right"
        )

        # Tableau des pseudos
        table = ttk.Frame(root, padding=(10, 4))
        table.pack(fill="both", expand=True)
        columns = ("pseudo", "etat", "info")
        self.tree = ttk.Treeview(
            table, columns=columns, show="headings", selectmode="extended"
        )
        self.tree.heading("pseudo", text="Créateur")
        self.tree.heading("etat", text="État")
        self.tree.heading("info", text="Détail")
        self.tree.column("pseudo", width=190, anchor="w")
        self.tree.column("etat", width=110, anchor="w")
        self.tree.column("info", width=390, anchor="w")
        self.tree.tag_configure("live", foreground=COLOR_LIVE)
        self.tree.tag_configure("error", foreground=COLOR_ERROR)
        self.tree.tag_configure("idle", foreground=COLOR_IDLE)
        self.tree.tag_configure("stale", foreground=COLOR_ERROR)
        self.tree.pack(side="left", fill="both", expand=True)

        scroll = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview)
        scroll.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.bind("<Double-1>", self._open_selected_live)
        self.tree.bind("<Delete>", lambda _event: self._remove_selected())
        # Windows : ni Ctrl+A ni clic droit ne sont fournis par Tkinter.
        for sequence in ("<Control-a>", "<Control-A>"):
            self.tree.bind(sequence, self._select_all_rows)
        self.tree.bind("<Button-3>", self._tree_menu)

        # Zone d'ajout
        bottom = ttk.Frame(root, padding=(10, 4, 10, 10))
        bottom.pack(fill="x")

        ttk.Label(bottom, text="Ajouter un pseudo :").grid(row=0, column=0, sticky="w")
        self.entry = ttk.Entry(bottom)
        self.entry.grid(row=0, column=1, sticky="ew", padx=(6, 6))
        self.entry.bind("<Return>", self._on_add_typed)
        for sequence in ("<Control-a>", "<Control-A>"):
            self.entry.bind(sequence, lambda _event: self._select_all_in(self.entry))
        self.entry.bind("<Control-v>", lambda _event: self._paste_into(self.entry))
        self.entry.bind("<Button-3>", lambda event: self._entry_menu(event, self.entry))
        ttk.Button(bottom, text="Ajouter", command=self._on_add_typed).grid(
            row=0, column=2
        )

        self.hint_var = tk.StringVar(
            value=f"Maximum {self.config.max_channels} pseudos."
        )
        ttk.Label(bottom, textvariable=self.hint_var, foreground=COLOR_IDLE).grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(4, 8)
        )

        buttons = ttk.Frame(bottom)
        buttons.grid(row=2, column=0, columnspan=3, sticky="ew")
        ttk.Button(buttons, text="Coller une liste…", command=self._paste_dialog).pack(
            side="left"
        )
        ttk.Button(buttons, text="Importer…", command=self._import_file).pack(
            side="left", padx=6
        )
        ttk.Button(buttons, text="Supprimer", command=self._remove_selected).pack(
            side="left"
        )
        ttk.Button(
            buttons, text="Ouvrir le LIVE", command=self._open_selected_live
        ).pack(side="left", padx=6)
        ttk.Button(buttons, text="Diagnostic", command=self._diagnose_selected).pack(
            side="left"
        )
        ttk.Button(buttons, text="Quitter", command=self._quit).pack(side="right")
        ttk.Button(buttons, text="Journal", command=self._open_log).pack(
            side="right", padx=6
        )
        ttk.Button(buttons, text="Réglages…", command=self._safe_settings).pack(
            side="right"
        )

        # Options (appliquées la prochaine fois que LiveAlert démarre)
        options = ttk.Frame(bottom)
        options.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(8, 0))
        self.start_alert_var = tk.BooleanVar(
            value=bool(self.config.notify_on_start_if_live)
        )
        ttk.Checkbutton(
            options,
            text="Me prévenir aussi des LIVE déjà en cours quand je lance LiveAlert",
            variable=self.start_alert_var,
            command=self._toggle_start_alerts,
        ).pack(side="left")
        if sys.platform.startswith("win"):
            self.autostart_var = tk.BooleanVar(value=autostart.is_enabled())
            ttk.Checkbutton(
                options,
                text="Démarrer avec Windows",
                variable=self.autostart_var,
                command=self._toggle_autostart,
            ).pack(side="left", padx=(18, 0))

        bottom.columnconfigure(1, weight=1)

    # -- rafraîchissement --------------------------------------------------

    def _pump(self) -> None:
        """Boucle de rafraîchissement (thread principal Tk)."""
        if self._closing:
            return
        try:
            while True:
                event = self._queue.get_nowait()
                if event == "show":
                    self._show_now()
                elif event == "refresh":
                    self._refresh()
                elif event == "settings":
                    self._settings_dialog()
                elif event == "diag":
                    self._show_diag_result()
        except queue.Empty:
            pass
        except Exception as exc:
            self.log.debug(f"File d'événements : {exc!r}")

        try:
            self._refresh()
        except Exception as exc:
            self.log.error(f"Rafraîchissement de la fenêtre : {exc!r}")
        self.root.after(REFRESH_MS, self._pump)

    def _stale_after(self) -> float:
        """Au-delà de ce délai, un état n'est plus présenté comme actuel."""
        interval = self.config.effective_interval(max(1, len(self.monitor.channels)))
        return max(900.0, 2.0 * float(interval))

    def _row_view(self, row: dict) -> tuple[tuple, tuple]:
        state, detail, tag = describe_row(row, time.time(), self._stale_after())
        return (f"@{row['user']}", state, detail), (tag,)

    def _refresh(self) -> None:
        rows = self.monitor.snapshot()
        order = [row["user"] for row in rows]

        if order != self._order:
            self.tree.delete(*self.tree.get_children())
            self._items.clear()
            for row in rows:
                values, tags = self._row_view(row)
                iid = self.tree.insert("", "end", values=values, tags=tags)
                self._items[row["user"]] = iid
            self._order = order
        else:
            for row in rows:
                iid = self._items.get(row["user"])
                if iid:
                    values, tags = self._row_view(row)
                    self.tree.item(iid, values=values, tags=tags)

        live = sum(1 for row in rows if row["live"])
        parts = [plural(len(rows), "pseudo")]
        if live:
            parts.append(f"{live} en direct")
        if self.monitor.is_paused:
            parts.append("surveillance en pause")
        elif self.monitor.progress_line():
            # Un tour est en cours : on montre l'avancement, pas « 0 min 00 s ».
            parts.append(self.monitor.progress_line())
        else:
            remaining = self.monitor.next_check_in()
            if remaining is not None:
                parts.append(
                    f"prochain contrôle dans {remaining // 60} min {remaining % 60:02d} s"
                )
            else:
                parts.append("contrôle imminent")

        never = sum(
            1 for row in rows if row.get("checked_at") is None and not row.get("errors")
        )
        failing = sum(1 for row in rows if row.get("errors"))
        ages = [
            time.time() - float(row["checked_at"])
            for row in rows
            if row.get("checked_at") is not None
        ]
        if never:
            parts.append(f"{never} en attente")
        if failing:
            parts.append(f"{failing} sans réponse")
        if not never and not failing and ages and max(ages) > self._stale_after():
            parts.append(f"dernier contrôle réussi {age_text(max(ages))}")
        summary = getattr(self.monitor, "last_summary", None)
        if summary is not None and getattr(summary, "blocked", False):
            parts.append("TikTok a refusé certains contrôles")
        self.status_var.set("  ·  ".join(parts))
        self.pause_button.configure(
            text="Reprendre" if self.monitor.is_paused else "Mettre en pause"
        )
        if rows:
            self.hint_var.set(
                f"{len(rows)}/{self.config.max_channels} pseudos — "
                "double-clic sur un LIVE pour l'ouvrir"
            )
        else:
            self.hint_var.set(
                "Ta liste est vide : tape un pseudo ci-dessus ou clique sur "
                "« Coller une liste… ». C'est tout, la surveillance démarre seule."
            )

    # -- actions -----------------------------------------------------------

    def _check_now(self) -> None:
        if self.monitor.is_paused:
            self.monitor.resume()
        self.monitor.check_now()

    def _toggle_pause(self) -> None:
        self.monitor.toggle_pause()
        self._refresh()

    def _test_notify(self) -> None:
        ok = self.notifier.test()
        method = self.notifier.backend
        if ok:
            self.messagebox.showinfo(
                "Test de notification",
                f"Notification envoyée ({method}).\n\n"
                "Tu devrais la voir en bas à droite de l'écran.",
            )
        else:
            self.messagebox.showwarning(
                "Test de notification",
                "Windows n'a pas affiché la notification.\n\n"
                + "\n".join(self.notifier.diagnose())
                + "\n\nVérifie aussi l'« Assistance à la concentration » "
                "dans les paramètres Windows.",
            )

    def _on_add_typed(self, _event=None) -> None:
        text = self.entry.get().strip()
        if not text:
            return
        self.entry.delete(0, "end")
        self._add_text(text)

    def _add_text(self, text: str) -> None:
        listing = extract_usernames(text, max_channels=10_000)
        if not listing.channels:
            self.messagebox.showinfo(
                "Aucun pseudo reconnu",
                "Ce texte ne contient pas de pseudo TikTok.\n\n"
                "Écritures acceptées : @nom, nom, ou l'adresse complète du profil.",
            )
            return

        # Un seul nom tapé à la main : on l'ajoute directement.
        # Un fichier ou une page collée : on montre la liste et on laisse choisir.
        if len(listing.channels) == 1:
            self._add_names(listing.channels)
            return

        try:
            chosen = self._choose_names(listing.channels, list(self.monitor.channels))
        except Exception as exc:
            self.log.warning(f"Écran de choix indisponible ({exc!r}) : ajout direct.")
            chosen = list(listing.channels)

        if chosen is None:  # l'utilisateur a annulé
            return
        if not chosen:
            self.messagebox.showinfo(
                "Ajout", "Aucun nom sélectionné : rien n'a été ajouté."
            )
            return
        self._add_names(chosen)

    def _select_all_rows(self, _event=None):
        """Ctrl+A : sélectionne tous les créateurs de la liste."""
        try:
            self.tree.selection_set(self.tree.get_children())
        except Exception as exc:
            self.log.debug(f"Sélection globale impossible : {exc!r}")
        return "break"

    def _select_all_in(self, widget):
        """Ctrl+A dans un champ de saisie."""
        try:
            widget.event_generate("<<SelectAll>>")
        except Exception:
            pass
        try:
            if isinstance(widget, self.tk.Text):
                widget.tag_add("sel", "1.0", "end-1c")
            else:
                widget.selection_range(0, "end")
                widget.icursor("end")
        except Exception as exc:
            self.log.debug(f"Sélection dans le champ impossible : {exc!r}")
        return "break"

    def _paste_into(self, widget):
        """Colle le presse-papiers à l'endroit du curseur."""
        try:
            widget.event_generate("<<Paste>>")
        except Exception as exc:
            self.log.debug(f"Collage impossible : {exc!r}")
        return "break"

    def _entry_menu(self, event, widget):
        """Clic droit dans un champ : coller, copier, tout sélectionner."""
        tk = self.tk
        menu = tk.Menu(self.root, tearoff=False)
        menu.add_command(label="Coller", command=lambda: self._paste_into(widget))
        menu.add_command(
            label="Copier",
            command=lambda: widget.event_generate("<<Copy>>"),
        )
        menu.add_command(
            label="Couper",
            command=lambda: widget.event_generate("<<Cut>>"),
        )
        menu.add_separator()
        menu.add_command(
            label="Tout sélectionner (Ctrl+A)",
            command=lambda: self._select_all_in(widget),
        )
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
        return "break"

    def _tree_menu(self, event):
        """Clic droit dans la liste : sélection, suppression, LIVE, diagnostic."""
        tk = self.tk
        row = self.tree.identify_row(event.y)
        if row and row not in self.tree.selection():
            self.tree.selection_set(row)

        menu = tk.Menu(self.root, tearoff=False)
        menu.add_command(
            label="Tout sélectionner (Ctrl+A)", command=self._select_all_rows
        )
        menu.add_command(
            label="Supprimer la sélection (Suppr)", command=self._remove_selected
        )
        menu.add_separator()
        menu.add_command(label="Ouvrir le LIVE", command=self._open_selected_live)
        menu.add_command(label="Diagnostic", command=self._diagnose_selected)
        menu.add_separator()
        menu.add_command(label="Copier les pseudos", command=self._copy_selection)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
        return "break"

    def _copy_selection(self, _event=None):
        """Copie les pseudos sélectionnés (pour les coller ailleurs)."""
        rows = self.tree.selection()
        if not rows:
            return
        names = [self.tree.item(row, "values")[0] for row in rows]
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append("\n".join(names))
            self.messagebox.showinfo(
                "Copier",
                f"{plural(len(names), 'pseudo')} copié(s) dans le presse-papiers.",
            )
        except Exception as exc:
            self.log.warning(f"Copie des pseudos impossible : {exc!r}")

    def _choose_names(self, names: list[str], already: list[str]) -> list[str] | None:
        """Demande quels créateurs ajouter. None = annulé.

        Indispensable après un export TikTok : la liste peut contenir des
        centaines de comptes pour 50 places.
        """
        tk, ttk = self.tk, self.ttk
        known = {name.lstrip("@").strip().lower() for name in already}
        free_slots = max(0, self.config.max_channels - len(already))

        top = tk.Toplevel(self.root)
        top.title("Qui veux-tu surveiller ?")
        top.geometry("620x500")
        top.minsize(480, 320)
        top.transient(self.root)

        ttk.Label(
            top,
            text=(
                f"{len(names)} créateur(s) trouvé(s) — "
                f"{free_slots} place(s) libre(s) sur {self.config.max_channels}."
            ),
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w", padx=12, pady=(12, 2))
        ttk.Label(
            top,
            text=(
                "Clique sur les noms à ajouter : Ctrl+clic pour en prendre "
                "plusieurs, Maj+clic pour une suite. Double-clic = ajouter."
            ),
            foreground=COLOR_IDLE,
        ).pack(anchor="w", padx=12, pady=(0, 8))

        frame = ttk.Frame(top)
        frame.pack(fill="both", expand=True, padx=12)
        tree = ttk.Treeview(
            frame,
            columns=("nom", "etat"),
            show="headings",
            selectmode="extended",
            height=14,
        )
        tree.heading("nom", text="Créateur")
        tree.heading("etat", text="")
        tree.column("nom", width=300, anchor="w")
        tree.column("etat", width=230, anchor="w")
        tree.tag_configure("known", foreground=COLOR_IDLE)
        tree.tag_configure("live", foreground=COLOR_LIVE)
        scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        rows: dict[str, str] = {}
        known_count = 0
        free_names: list[str] = []
        for name in names:
            key = name.lstrip("@").strip().lower()
            if key in known:
                label, tags = "déjà surveillé", ("known",)
                known_count += 1
            else:
                label, tags = "", ()
                free_names.append(name)
            rows[tree.insert("", "end", values=(f"@{name}", label), tags=tags)] = name

        result: dict[str, list[str] | None] = {"value": None}

        def select_all() -> None:
            tree.selection_set(
                [
                    iid
                    for iid, name in rows.items()
                    if name.lstrip("@").strip().lower() not in known
                ][:free_slots]
            )

        def confirm(_event=None) -> None:
            result["value"] = [
                rows[iid]
                for iid in tree.selection()
                if rows[iid].lstrip("@").strip().lower() not in known
            ]
            top.destroy()

        bar = ttk.Frame(top)
        bar.pack(fill="x", padx=12, pady=12)
        ttk.Label(
            bar,
            text=(
                f"{known_count} déjà dans ta liste."
                if known_count
                else "Aucun n'est encore dans ta liste."
            ),
            foreground=COLOR_IDLE,
        ).pack(side="left")
        ttk.Button(bar, text="Ajouter la sélection", command=confirm).pack(side="right")
        ttk.Button(bar, text="Annuler", command=top.destroy).pack(side="right", padx=6)
        ttk.Button(bar, text="Tout prendre", command=select_all).pack(
            side="right", padx=(0, 6)
        )

        tree.bind("<Double-1>", confirm)
        tree.focus_set()
        # Si tout tient dans les places libres, on pré-sélectionne (valider
        # = tout prendre). Sinon on ne coche rien : c'est à toi de choisir.
        if free_names and len(free_names) <= free_slots:
            tree.selection_set(
                [
                    iid
                    for iid, name in rows.items()
                    if name.lstrip("@").strip().lower() not in known
                ]
            )
        top.grab_set()
        self.root.wait_window(top)
        return result["value"]

    def _add_names(self, names: list[str]) -> None:
        current = list(self.monitor.channels)
        added, duplicates, full = merge_channels(
            current, names, self.config.max_channels
        )

        if added:
            save_channel_names(current + added)
            self.monitor.reload_channels(force=True)
            self._queue.put("refresh")

        message = []
        if added:
            message.append(f"{plural(len(added), 'pseudo')} ajouté(s).")
        if duplicates:
            message.append(f"{duplicates} déjà présent(s).")
        if full:
            message.append(
                f"Limite de {self.config.max_channels} pseudos atteinte : "
                "les suivants n'ont pas été ajoutés."
            )
        if not added and not full:
            message.append("Rien à ajouter.")
        self.messagebox.showinfo("Ajout", "\n".join(message))

    def _paste_dialog(self) -> None:
        tk, ttk = self.tk, self.ttk
        top = tk.Toplevel(self.root)
        top.title("Coller une liste de créateurs")
        top.geometry("620x400")
        top.transient(self.root)

        ttk.Label(
            top,
            text=(
                "Colle ici la page « Abonnements » de TikTok (Ctrl+A/Ctrl+C), "
                "un export, ou une liste de pseudos.\n"
                "Seuls les pseudos seront conservés."
            ),
            justify="left",
        ).pack(anchor="w", padx=10, pady=(10, 4))

        text = tk.Text(top, wrap="word", height=15)
        text.pack(fill="both", expand=True, padx=10, pady=6)
        text.bind("<Button-3>", lambda event: self._entry_menu(event, text))
        for sequence in ("<Control-a>", "<Control-A>"):
            text.bind(sequence, lambda _event: self._select_all_in(text))
        try:
            clip = self.root.clipboard_get()
            if clip:
                text.insert("1.0", clip)
        except Exception:
            pass

        bar = ttk.Frame(top)
        bar.pack(fill="x", padx=10, pady=(0, 10))

        def confirm() -> None:
            content = text.get("1.0", "end")
            top.destroy()
            self._add_text(content)

        ttk.Button(bar, text="Ajouter ces pseudos", command=confirm).pack(side="right")
        ttk.Button(bar, text="Annuler", command=top.destroy).pack(side="right", padx=6)

    def _import_file(self) -> None:
        from tkinter import filedialog

        path = filedialog.askopenfilename(
            title="Choisir un fichier contenant tes créateurs",
            filetypes=[
                ("Fichiers texte ou JSON", "*.txt *.json *.html *.csv"),
                ("Tous les fichiers", "*.*"),
            ],
        )
        if not path:
            return
        try:
            text = Path(path).read_text(encoding="utf-8-sig", errors="replace")
        except OSError as exc:
            self.messagebox.showerror("Lecture impossible", str(exc))
            return
        self._add_text(text)

    def _remove_selected(self) -> None:
        selected = self.tree.selection()
        if not selected:
            self.messagebox.showinfo(
                "Supprimer",
                "Sélectionne d'abord un ou plusieurs pseudos dans la liste.",
            )
            return
        names = {self.tree.item(iid, "values")[0].lstrip("@") for iid in selected}
        if not self.messagebox.askokcancel(
            "Supprimer", format_removal_question(sorted(names))
        ):
            return
        remaining = [user for user in self.monitor.channels if user not in names]
        save_channel_names(remaining)
        self.monitor.reload_channels(force=True)
        self._queue.put("refresh")

    def _toggle_start_alerts(self) -> None:
        """Enregistre le choix : prévenir (ou non) des LIVE déjà en cours."""
        wanted = bool(self.start_alert_var.get())
        self.config.notify_on_start_if_live = wanted
        try:
            save_config(self.config)
        except OSError as exc:
            self.log.warning(f"Réglage non enregistré : {exc!r}")
            self.start_alert_var.set(not wanted)
            self.messagebox.showwarning(
                "Réglage non enregistré",
                f"Impossible d'écrire config.json : {exc}",
            )
            return
        self.log.info(
            f"LIVE déjà en cours au lancement : {'signalé' if wanted else 'ignoré'}."
        )

    def _toggle_autostart(self) -> None:
        wanted = bool(self.autostart_var.get())
        ok = autostart.enable() if wanted else autostart.disable()
        if not ok:
            self.autostart_var.set(autostart.is_enabled())
            self.messagebox.showwarning(
                "Démarrer avec Windows",
                "Windows n'a pas accepté la modification.\n\n"
                "Tu peux le faire à la main : clic droit sur LiveAlert → "
                "« Envoyer vers » → « Bureau (créer un raccourci) », puis "
                "glisse ce raccourci dans « Démarrage » (touche Windows + R, "
                "tape « shell:startup »).",
            )
        else:
            self.log.info(
                f"Démarrage avec Windows : {'activé' if wanted else 'désactivé'}."
            )

    def _open_selected_live(self, _event=None) -> None:
        selected = self.tree.selection()
        if not selected:
            return
        name = self.tree.item(selected[0], "values")[0].lstrip("@")
        try:
            webbrowser.open(f"https://www.tiktok.com/@{name}/live")
        except Exception as exc:
            self.log.warning(f"Ouverture du LIVE impossible : {exc!r}")

    def _diagnose_selected(self) -> None:
        """Interroge TikTok pour un créateur et montre tout ce qu'il répond."""
        selection = self.tree.selection()
        if not selection:
            self.messagebox.showinfo(
                "Diagnostic",
                "Sélectionne d'abord un créateur dans la liste, puis clique "
                "sur « Diagnostic ».",
            )
            return
        user = self.tree.item(selection[0], "values")[0].lstrip("@")
        if not user:
            return

        tk, ttk = self.tk, self.ttk
        top = tk.Toplevel(self.root)
        self._diag_win = top
        top.title(f"Diagnostic — @{user}")
        top.geometry("760x460")
        top.transient(self.root)

        self._diag_text = tk.Text(top, wrap="word", height=20)
        self._diag_text.pack(fill="both", expand=True, padx=10, pady=(10, 4))
        self._diag_text.insert(
            "1.0",
            f"Interrogation de TikTok pour @{user}…\n\n"
            "Cela prend quelques secondes. Ne ferme pas cette fenêtre.",
        )
        self._diag_text.configure(state="disabled")
        self._diag_text.bind(
            "<Button-3>", lambda event: self._entry_menu(event, self._diag_text)
        )

        bar = ttk.Frame(top)
        bar.pack(fill="x", padx=10, pady=(0, 10))
        state = {"text": ""}

        def copy() -> None:
            if not state["text"]:
                return
            try:
                self.root.clipboard_clear()
                self.root.clipboard_append(state["text"])
                note.configure(text="Copié ! Colle-le dans la conversation.")
            except Exception as exc:
                note.configure(text=f"Copie impossible : {exc}")

        note = ttk.Label(bar, text="", foreground=COLOR_IDLE)
        note.pack(side="left")

        def close() -> None:
            self._diag_win = None
            self._diag_text = None
            top.destroy()

        ttk.Button(bar, text="Copier", command=copy).pack(side="right")
        ttk.Button(bar, text="Fermer", command=close).pack(side="right", padx=6)
        top.protocol("WM_DELETE_WINDOW", close)

        def work() -> None:
            try:
                info = self.monitor.detector.probe(user)
            except Exception as exc:
                info = {"pseudo": user, "erreur": f"{type(exc).__name__}: {exc}"}
            self._diag_pending = {"user": user, "text": self._format_probe(user, info)}
            self._queue.put("diag")

        import threading

        threading.Thread(target=work, name="livealert-diagnostic", daemon=True).start()

    def _format_probe(self, user: str, info: dict) -> str:
        """Présente le diagnostic en français, sans jargon inutile."""
        room = info.get("salle_lue")
        api = info.get("api_live")
        lines = [
            f"Diagnostic LiveAlert — @{user}",
            f"Date : {time.strftime('%d/%m/%Y %H:%M:%S')}",
            "",
        ]
        if "erreur" in info:
            lines.append(f"ÉCHEC RÉSEAU : {info['erreur']}")
        else:
            lines.append(f"Adresse testée    : {info.get('url')}")
            lines.append(f"Réponse HTTP      : {info.get('http')}")
            redirect = info.get("redirection") or "(aucune)"
            lines.append(f"Redirection       : {redirect}")
            lines.append(f"Taille de la page : {info.get('taille_page')} octets")
            lines.append(
                f"Données de LIVE   : {'oui' if info.get('page_de_live') else 'non'}"
            )
            lines.append(
                f"Page de contrôle  : "
                f"{'oui' if info.get('page_de_verification') else 'non'}"
            )
            lines.append(
                f"'roomId' présent  : "
                f"{'oui' if info.get('roomId_dans_le_texte') else 'non'}"
            )
            if room:
                owned = "c'est bien la sienne" if room.get("mine") else "pas identifiée"
                lines.append(
                    f"Salle lue         : salle {room.get('room_id')}, "
                    f"statut {room.get('status')}, "
                    f"propriétaire {room.get('owner') or '?'} ({owned})"
                )
            else:
                lines.append("Salle lue         : aucune")
            if "check_alive" in info:
                lines.append(f"Confirmation API  : {info['check_alive']}")
            if isinstance(api, dict):
                lines.append(
                    f"API web (salle)   : salle {api.get('room_id')}, "
                    f"titre {api.get('title')!r}"
                )
            else:
                lines.append(f"API web (salle)   : {api}")
            lines.append(f"Verdict           : {_probe_verdict(info)}")
        lines.extend(
            [
                "",
                "Envoie ce texte tel quel : il permet de corriger la détection.",
            ]
        )
        return "\n".join(lines)

    def _show_diag_result(self) -> None:
        payload = self._diag_pending
        if not payload or self._diag_text is None:
            return
        text = payload.get("text", "")
        try:
            self._diag_text.configure(state="normal")
            self._diag_text.delete("1.0", "end")
            self._diag_text.insert("1.0", text)
            self._diag_text.configure(state="disabled")
        except Exception as exc:
            self.log.warning(f"Affichage du diagnostic impossible : {exc!r}")

    INTERVALS = (
        (120, "2 minutes — plus réactif"),
        (180, "3 minutes — recommandé"),
        (300, "5 minutes — plus discret"),
        (600, "10 minutes — très discret"),
    )

    def _safe_settings(self) -> None:
        """Ouvre les réglages ; en cas de pépin, dit pourquoi au lieu de rien."""
        try:
            self._settings_dialog()
        except Exception as exc:
            self.log.error(f"Fenêtre de réglages impossible : {exc!r}")
            self.messagebox.showwarning(
                "Réglages",
                "La fenêtre de réglages n'a pas pu s'ouvrir.\n\n"
                f"{type(exc).__name__} : {exc}\n\n"
                "Le reste de LiveAlert continue de fonctionner. "
                "Les réglages restent modifiables dans config.json.",
            )

    def _settings_dialog(self) -> None:
        """Réglages dans l'application (plus de fichier .json à ouvrir)."""
        tk, ttk = self.tk, self.ttk
        config = self.config

        existing = self._settings_win
        if existing is not None:
            try:
                existing.lift()
                existing.focus_force()
                return
            except Exception:
                self._settings_win = None

        top = tk.Toplevel(self.root)
        self._settings_win = top
        top.title("Réglages")
        top.geometry("560x430")
        top.transient(self.root)

        body = ttk.Frame(top, padding=14)
        body.pack(fill="both", expand=True)

        ttk.Label(
            body, text="Rythme des vérifications", font=("Segoe UI", 10, "bold")
        ).pack(anchor="w")
        labels = [label for _value, label in self.INTERVALS]
        by_label = {label: value for value, label in self.INTERVALS}
        closest = min(
            self.INTERVALS,
            key=lambda item: abs(item[0] - config.check_interval_seconds),
        )[1]
        interval_var = tk.StringVar(value=closest)
        ttk.Combobox(
            body,
            textvariable=interval_var,
            values=labels,
            state="readonly",
            width=34,
        ).pack(anchor="w", pady=(4, 2))
        ttk.Label(
            body,
            text="Plus le rythme est lent, moins TikTok risque de bloquer ta connexion.",
            foreground=COLOR_IDLE,
        ).pack(anchor="w", pady=(0, 14))

        watched = len(self.monitor.channels)
        ttk.Label(
            body, text="Nombre maximum de créateurs", font=("Segoe UI", 10, "bold")
        ).pack(anchor="w")
        floor = max(10, watched)
        cap_var = tk.IntVar(value=max(config.max_channels, floor))
        ttk.Spinbox(
            body, from_=floor, to=200, increment=10, textvariable=cap_var, width=8
        ).pack(anchor="w", pady=(4, 2))
        ttk.Label(
            body,
            text=(
                f"Tu en surveilles {watched} actuellement. "
                "Au-delà de ~75, un tour complet prend plus de 3 minutes."
            ),
            foreground=COLOR_IDLE,
        ).pack(anchor="w", pady=(0, 14))

        sound_var = tk.BooleanVar(value=bool(config.notification_sound))
        click_var = tk.BooleanVar(value=bool(config.open_live_on_click))
        ttk.Checkbutton(
            body, text="Jouer un son avec la notification", variable=sound_var
        ).pack(anchor="w", pady=2)
        ttk.Checkbutton(
            body,
            text="Ouvrir le LIVE quand je clique sur la notification",
            variable=click_var,
        ).pack(anchor="w", pady=2)

        bar = ttk.Frame(top, padding=(14, 0, 14, 14))
        bar.pack(fill="x")

        def close() -> None:
            self._settings_win = None
            top.destroy()

        def save_settings() -> None:
            config.check_interval_seconds = int(
                by_label.get(interval_var.get(), config.check_interval_seconds)
            )
            try:
                cap = int(float(cap_var.get()))
            except Exception:
                cap = config.max_channels
            config.max_channels = max(floor, min(200, cap))
            config.notification_sound = bool(sound_var.get())
            config.open_live_on_click = bool(click_var.get())
            try:
                save_config(config)
            except OSError as exc:
                self.messagebox.showwarning(
                    "Réglages", f"Impossible d'enregistrer : {exc}"
                )
                return
            if watched < config.max_channels:
                self.monitor.reload_channels(force=True)
            self._queue.put("refresh")
            self.log.info(
                f"Réglages enregistrés : {config.check_interval_seconds}s, "
                f"max {config.max_channels}, son {config.notification_sound}, "
                f"clic {config.open_live_on_click}."
            )
            close()

        ttk.Button(bar, text="Enregistrer", command=save_settings).pack(side="right")
        ttk.Button(bar, text="Annuler", command=close).pack(side="right", padx=6)
        top.protocol("WM_DELETE_WINDOW", close)
        top.focus_force()

    def _open_log(self) -> None:
        from livealert.tray import open_text

        open_text(log_path())

    # -- fermeture ---------------------------------------------------------

    def _on_close(self) -> None:
        """La croix ne quitte pas : la surveillance continue dans l'icône."""
        self.root.withdraw()
        if not self._closed_hint_shown:
            self._closed_hint_shown = True
            try:
                self.notifier.send_text(
                    "LiveAlert continue en arrière-plan",
                    "La surveillance reste active (icône près de l'horloge). "
                    "Clic droit sur l'icône → Ouvrir la fenêtre.",
                )
            except Exception:
                pass

    def _quit(self) -> None:
        if not self.messagebox.askokcancel(
            "Quitter LiveAlert", "Arrêter la surveillance et fermer le programme ?"
        ):
            return
        self._closing = True
        try:
            self.monitor.stop()
        finally:
            try:
                if self.on_quit:
                    self.on_quit()
            finally:
                self.root.destroy()

    def _show_now(self) -> None:
        try:
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()
        except Exception:
            pass

    # -- API pour le reste du programme -----------------------------------

    def show(self) -> None:
        """Demande l'affichage (appelable depuis un autre thread)."""
        self._queue.put("show")

    def notify_change(self) -> None:
        self._queue.put("refresh")

    def open_settings(self) -> None:
        """Ouvre la fenêtre de réglages (appelable depuis un autre thread)."""
        self._queue.put("settings")

    def mainloop(self) -> None:
        try:
            self.root.mainloop()
        except KeyboardInterrupt:
            self._quit()


def create(monitor, notifier, config, on_quit=None) -> Window:
    """Construit la fenêtre (sans l'afficher : elle apparaît au mainloop)."""
    return Window(monitor, notifier, config, on_quit=on_quit)
