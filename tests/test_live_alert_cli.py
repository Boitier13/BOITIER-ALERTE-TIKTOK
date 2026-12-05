"""Tests de la ligne de commande de LiveAlert (--check, --list, --add...)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "live_alert"))

from livealert import cli, settings  # noqa: E402
from livealert.detector import LiveStatus  # noqa: E402


class StubDetector:
    """Remplace le détecteur réseau : aucune requête pendant les tests."""

    backend = "simule"
    statuses: dict = {}
    instances = []

    def __init__(self, config):
        self.config = config
        StubDetector.instances.append(self)

    def check(self, user):
        return StubDetector.statuses.get(user, LiveStatus(user=user, live=False))

    def pause_between(self):
        pass


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """Isole LiveAlert dans un dossier temporaire."""
    monkeypatch.setattr(settings, "app_dir", lambda: tmp_path)
    monkeypatch.setattr(cli, "LiveDetector", StubDetector)
    StubDetector.statuses = {}
    StubDetector.instances = []
    return tmp_path


def write_channels(workspace, text):
    (workspace / "channels.txt").write_text(text, encoding="utf-8")


class _NullNotifier:
    def send(self, user, title=None):
        return True

    def test(self):
        return True

    def diagnose(self):
        return []


def make_detached_monitor(workspace):
    """Moniteur sans thread, pour tester la fenêtre sans réseau."""
    from livealert.detector import LiveStatus as _LiveStatus
    from livealert.monitor import Monitor

    class _Detector:
        def check(self, user):
            return _LiveStatus(user=user, live=False)

    monitor = Monitor(
        settings.Config(),
        _Detector(),
        state_file=workspace / "state.json",
        channels_file=workspace / "channels.txt",
        sleeper=lambda _seconds: None,
    )
    monitor.reload_channels(force=True)
    return monitor, None, [], None


def test_version(workspace, capsys):
    assert cli.main(["--version"]) == 0
    assert "LiveAlert TikTok" in capsys.readouterr().out


def test_add_then_list(workspace, capsys):
    assert cli.main(["--add", "@fan_uno", "https://www.tiktok.com/@fan_dos/live"]) == 0
    capsys.readouterr()
    assert cli.main(["--list"]) == 0
    output = capsys.readouterr().out
    assert "@fan_uno" in output
    assert "@fan_dos" in output


def test_add_deduplicates(workspace, capsys):
    cli.main(["--add", "@fan_uno"])
    capsys.readouterr()
    assert cli.main(["--add", "@fan_uno"]) == 1
    assert "doublon" in capsys.readouterr().out


def test_check_without_channels_explains_what_to_do(workspace, capsys):
    write_channels(workspace, "# seulement un commentaire\n")
    assert cli.main(["--check"]) == 1
    output = capsys.readouterr().out
    assert "Aucun pseudo" in output
    assert "channels.txt" in output


def test_check_reports_live_and_offline(workspace, capsys):
    write_channels(workspace, "@fan_uno\n@fan_dos\n")
    StubDetector.statuses = {
        "fan_uno": LiveStatus(
            user="fan_uno", live=True, room_id="7461234567890123456", title="Gros match"
        ),
        "fan_dos": LiveStatus(user="fan_dos", live=False),
    }
    assert cli.main(["--check"]) == 0
    output = capsys.readouterr().out
    assert "EN DIRECT" in output
    assert "Gros match" in output
    assert "hors ligne" in output
    assert "1 en direct, 1 hors ligne, 0 erreur" in output


def test_check_hints_about_cookies_when_login_required(workspace, capsys):
    write_channels(workspace, "@fan_uno\n")
    StubDetector.statuses = {
        "fan_uno": LiveStatus(
            user="fan_uno", live=False, error="connexion requise", kind="pays"
        )
    }
    cli.main(["--check"])
    output = capsys.readouterr().out
    assert "cookies.json" in output
    assert "CONNEXION DEMANDÉE" in output


def test_check_hints_about_waf(workspace, capsys):
    write_channels(workspace, "@fan_uno\n")
    StubDetector.statuses = {
        "fan_uno": LiveStatus(user="fan_uno", live=False, error="x", kind="bloque")
    }
    cli.main(["--check"])
    output = capsys.readouterr().out
    assert "limite les requêtes" in output


def test_check_only_limits_the_list(workspace, capsys):
    write_channels(workspace, "@fan_uno\n@fan_dos\n")
    cli.main(["--check", "--only", "@fan_dos"])
    detector = StubDetector.instances[-1]
    assert detector.config is not None
    output = capsys.readouterr().out
    assert "@fan_dos" in output
    assert "@fan_uno" not in output


def test_humanize_error_translates_common_failures():
    assert "Internet" in cli.humanize_error("Could not resolve host: tiktok.com")
    assert "délai" in cli.humanize_error("HTTPSConnectionPool: Read timed out")
    long_error = "x" * 200
    assert len(cli.humanize_error(long_error)) <= 95
    assert cli.humanize_error(long_error).endswith("…")


def test_reset_state(workspace, capsys):
    (workspace / "state.json").write_text("{}", encoding="utf-8")
    assert cli.main(["--reset-state"]) == 0
    assert not (workspace / "state.json").exists()


def test_import_from_json_export(workspace, capsys):
    export = workspace / "export_tiktok.json"
    export.write_text(
        '{"Following": [{"userName": "fan_uno"}, {"userName": "fan_dos"}]}',
        encoding="utf-8",
    )
    assert cli.main(["--import", str(export)]) == 0
    output = capsys.readouterr().out
    assert "2 pseudos ajoutés" in output
    assert f"Total : 2/{settings.Config().max_channels}" in output
    content = (workspace / "channels.txt").read_text(encoding="utf-8")
    assert "@fan_uno" in content and "@fan_dos" in content


def test_import_skips_already_known_pseudos(workspace, capsys):
    write_channels(workspace, "@fan_uno\n")
    source = workspace / "liste.txt"
    source.write_text("@fan_uno\n@fan_dos\n", encoding="utf-8")
    cli.main(["--import", str(source)])
    output = capsys.readouterr().out
    assert "1 pseudo ajouté" in output
    assert f"Total : 2/{settings.Config().max_channels}" in output


def test_import_respects_max_channels(workspace, capsys):
    (workspace / "config.json").write_text('{"max_channels": 2}', encoding="utf-8")
    source = workspace / "gros.txt"
    source.write_text("\n".join(f"@p{i}" for i in range(10)), encoding="utf-8")
    cli.main(["--import", str(source)])
    output = capsys.readouterr().out
    assert "2 pseudos ajoutés sur 10 reconnus" in output
    assert "Limite atteinte" in output


def test_import_explains_when_nothing_found(workspace, capsys):
    source = workspace / "vrac.txt"
    source.write_text(
        "bonjour, ceci n'est pas une liste de pseudos\n", encoding="utf-8"
    )
    assert cli.main(["--import", str(source)]) == 1
    output = capsys.readouterr().out
    assert "Aucun nouveau pseudo" in output
    assert "export de données TikTok" in output


def test_import_missing_file_is_harmless(workspace, capsys):
    assert cli.main(["--import", str(workspace / "absent.txt")]) == 1
    assert "Fichier introuvable" in capsys.readouterr().out


def test_import_reads_a_page_copied_from_browser(workspace, capsys):
    page = workspace / "page.html"
    page.write_text(
        '<a href="https://www.tiktok.com/@fan_uno">Fan Uno</a>'
        '<a href="https://www.tiktok.com/@fan_dos">Fan Dos</a>',
        encoding="utf-8",
    )
    assert cli.main(["--import", str(page)]) == 0
    assert "2 pseudos ajoutés" in capsys.readouterr().out


def test_show_lists_names_without_touching_the_list(workspace, capsys):
    source = workspace / "export.json"
    source.write_text(
        '{"Following": [{"userName": "fan_uno"}, {"userName": "fan_dos"}]}',
        encoding="utf-8",
    )
    write_channels(workspace, "@deja_la\n")
    before = (workspace / "channels.txt").read_text(encoding="utf-8")
    assert cli.main(["--show", str(source)]) == 0
    output = capsys.readouterr().out
    assert "2 pseudos trouvés" in output or "2 pseudos au total" in output
    assert "1. @fan_uno" in output
    assert "2. @fan_dos" in output
    assert "rien n'a été ajouté" in output
    # Le fichier de surveillance n'a pas bougé.
    assert (workspace / "channels.txt").read_text(encoding="utf-8") == before


def test_show_marks_names_already_watched(workspace, capsys):
    write_channels(workspace, "@fan_uno\n")
    source = workspace / "liste.txt"
    source.write_text("@fan_uno\n@fan_dos\n", encoding="utf-8")
    cli.main(["--show", str(source)])
    output = capsys.readouterr().out
    assert "déjà surveillé" in output


def test_show_with_live_flag_marks_live_creators(workspace, capsys):
    source = workspace / "liste.txt"
    source.write_text("@fan_uno\n@fan_dos\n", encoding="utf-8")
    StubDetector.statuses = {
        "fan_dos": LiveStatus(user="fan_dos", live=True, room_id="1")
    }
    assert cli.main(["--show", str(source), "--live"]) == 0
    output = capsys.readouterr().out
    assert "EN DIRECT" in output
    assert "meilleurs candidats" in output
    assert "--add @fan_dos" in output


def test_show_deduplicates_across_files(workspace, capsys):
    first = workspace / "a.txt"
    first.write_text("@fan_uno\n", encoding="utf-8")
    second = workspace / "b.txt"
    second.write_text("@fan_uno\n@fan_dos\n", encoding="utf-8")
    cli.main(["--show", str(first), str(second)])
    output = capsys.readouterr().out
    assert output.count("@fan_uno") == 1


def test_show_explains_when_file_has_no_pseudo(workspace, capsys):
    source = workspace / "vrac.txt"
    # Une phrase ne contient aucun pseudo (un mot seul, si : c'est un pseudo).
    source.write_text(
        "bonjour, ceci n'est pas une liste de pseudos\n", encoding="utf-8"
    )
    assert cli.main(["--show", str(source)]) == 1
    assert "Aucun pseudo trouvé" in capsys.readouterr().out


def test_start_monitor_sends_notification_and_refreshes_ui(workspace):
    import logging

    from livealert.cli import _start_monitor

    class RecordingNotifier:
        def __init__(self):
            self.sent = []

        def send(self, user, title=None):
            self.sent.append((user, title))
            return True

    notifier = RecordingNotifier()
    refreshed = []
    monitor, _detector = _start_monitor(
        settings.Config(),
        notifier,
        [lambda: refreshed.append(True)],
        logging.getLogger("test-livealert"),
    )

    monitor.apply(LiveStatus(user="foo", live=True, room_id="42", title="Ça joue"))
    assert notifier.sent == [("foo", "Ça joue")]
    assert refreshed  # la fenêtre / l'icône est prévenue pour se rafraîchir


def test_gui_module_does_not_require_tkinter_at_import_time():
    # La fenêtre n'est construite qu'à l'ouverture : si Tk manque, le reste
    # du programme (icône, surveillance) doit continuer de fonctionner.
    from livealert import gui

    assert callable(gui.create)


def test_gui_window_opens_when_tkinter_is_available(workspace):
    import pytest

    pytest.importorskip("tkinter", reason="Tkinter absent de cet environnement")
    import tkinter

    try:
        tkinter.Tk()
    except Exception:
        pytest.skip("aucun affichage graphique disponible")

    from livealert import gui

    write_channels(workspace, "@fan_uno\n")
    monitor, _detector, _alerts, _state = make_detached_monitor(workspace)
    window = gui.create(monitor, _NullNotifier(), settings.Config())
    try:
        assert window.root.title().startswith("LiveAlert")
        window._refresh()
    finally:
        window.root.destroy()


# -- fenêtre de gestion : logique sans Tkinter ------------------------------


def test_merge_channels_adds_without_duplicates():
    from livealert.gui import merge_channels

    added, duplicates, full = merge_channels(
        ["@deja_la"], ["@nouveau", "DEJA_LA", "@autre"], maximum=50
    )
    assert added == ["nouveau", "autre"]
    assert duplicates == 1
    assert full is False


def test_merge_channels_stops_at_the_limit():
    from livealert.gui import merge_channels

    added, _duplicates, full = merge_channels(["@a", "@b"], ["@c", "@d"], maximum=3)
    assert added == ["c"]
    assert full is True


def test_save_channel_names_keeps_the_header_comments(tmp_path):
    from livealert.settings import save_channel_names

    path = tmp_path / "channels.txt"
    path.write_text("# explication\n# deuxième ligne\n@vieux\n", encoding="utf-8")
    save_channel_names(["@neuf", "encore"], path)

    text = path.read_text(encoding="utf-8")
    assert "# explication" in text
    assert "# deuxième ligne" in text
    assert "vieux" not in text
    assert "@neuf" in text
    assert "@encore" in text


def test_a_second_launch_asks_the_running_copy_to_show_its_window(monkeypatch):
    import logging
    import socket
    import threading

    from livealert import cli

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    monkeypatch.setattr(cli, "LOCK_PORT", port)

    server = socket.socket()
    server.bind(("127.0.0.1", port))
    server.listen(1)
    shown = threading.Event()
    cli._serve_show_requests(server, shown.set, logging.getLogger("test"))
    try:
        assert cli._request_show() is True
        assert shown.wait(3), "la première copie n'a pas été prévenue"
    finally:
        server.close()


def test_request_show_reports_nothing_running(monkeypatch):
    import socket

    from livealert import cli

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    monkeypatch.setattr(cli, "LOCK_PORT", port)
    assert cli._request_show(timeout=0.3) is False


# -- diagnostic affiché dans la fenêtre (texte pur, sans Tkinter) ----------


def test_diagnostic_text_is_readable_for_a_live():
    from livealert.gui import Window

    info = {
        "pseudo": "pasteurmennard",
        "url": "https://www.tiktok.com/@pasteurmennard/live",
        "http": 200,
        "redirection": "",
        "taille_page": 812345,
        "page_de_live": True,
        "page_de_verification": False,
        "roomId_dans_le_texte": True,
        "salle_lue": {
            "room_id": "7461234567890123456",
            "status": "2",
            "owner": "pasteurmennard",
            "mine": True,
        },
        "check_alive": True,
        "api_live": {"room_id": "7461234567890123456", "title": "Culte en direct"},
    }
    text = Window._format_probe(None, "pasteurmennard", info)
    assert "Réponse HTTP      : 200" in text
    assert "statut 2" in text
    assert "c'est bien la sienne" in text
    assert "API web (salle)   : salle 7461234567890123456" in text


def test_diagnostic_text_reports_a_network_failure():
    from livealert.gui import Window

    text = Window._format_probe(None, "foo", {"pseudo": "foo", "erreur": "Timeout"})
    assert "ÉCHEC RÉSEAU : Timeout" in text


# -- suppression : question lisible même pour une longue sélection --------


def test_removal_question_lists_short_selections():
    from livealert.gui import format_removal_question

    text = format_removal_question(["foo", "bar"])
    assert "@foo" in text and "@bar" in text


def test_removal_question_summarises_a_long_selection():
    from livealert.gui import format_removal_question

    names = [f"createur{i}" for i in range(54)]
    text = format_removal_question(names)
    assert "ces 54 créateurs" in text
    assert "et 48 autres" in text
    assert len(text) < 400  # pas de pavé illisible


# -- l'écran doit refléter le présent, pas le passé ------------------------


def test_age_text_speaks_like_a_human():
    from livealert.gui import age_text

    assert age_text(5) == "à l'instant"
    assert age_text(60 * 4) == "il y a 4 min"
    assert age_text(3600 * 2 + 60 * 10) == "il y a 2 h 10"


def test_old_live_is_no_longer_presented_as_en_direct():
    from livealert.gui import describe_row

    now = 1_800_000_000.0
    row = {
        "user": "pasteurmennard",
        "live": True,
        "room_id": "7715835817534606081",
        "checked_at": now - 3600,  # dernière preuve : il y a une heure
    }
    state, detail, tag = describe_row(row, now, stale_after=900)
    assert state == "à re-vérifier"
    assert "salle 7715835817534606081" in detail
    assert "il y a 1 h" in detail
    assert "contrôle en retard" in detail
    assert tag == "stale"


def test_fresh_live_shows_its_age():
    from livealert.gui import describe_row

    now = 1_800_000_000.0
    row = {"user": "foo", "live": True, "room_id": "42", "checked_at": now - 120}
    state, detail, tag = describe_row(row, now, stale_after=900)
    assert state == "EN DIRECT"
    assert "vérifié il y a 2 min" in detail
    assert tag == "live"


def test_never_checked_row_says_en_attente():
    from livealert.gui import describe_row

    state, detail, tag = describe_row({"user": "foo", "live": False}, 1000.0, 900)
    assert state == "en attente"
    assert "pas encore vérifié" in detail
    assert tag == "idle"


def test_offline_row_shows_when_it_was_checked():
    from livealert.gui import describe_row

    now = 1_800_000_000.0
    state, detail, tag = describe_row(
        {"user": "foo", "live": False, "checked_at": now - 300}, now, 900
    )
    assert state == "hors ligne"
    assert "vérifié il y a 5 min" in detail


def test_error_row_is_reported_as_no_answer():
    from livealert.gui import describe_row

    state, detail, tag = describe_row(
        {"user": "foo", "live": False, "errors": 2, "last_error": "ProbeError: WAF"},
        1000.0,
        900,
    )
    assert state == "pas de réponse"
    assert "WAF" in detail
    assert tag == "error"


def test_live_from_a_previous_run_is_not_shown_as_en_direct():
    """Le cas exact du 5 décembre : état repris, jamais revérifié."""
    from livealert.gui import describe_row

    state, detail, tag = describe_row(
        {
            "user": "pasteurmennard",
            "live": True,
            "room_id": "7715835817534606081",
            "checked_at": None,
        },
        1_800_000_000.0,
        900,
    )
    assert state == "à re-vérifier"
    assert "pas encore revérifié" in detail
    assert "7715835817534606081" in detail
    assert tag == "stale"


def test_live_kept_during_a_tiktok_block_says_so():
    from livealert.gui import describe_row

    now = 1_800_000_000.0
    state, detail, _tag = describe_row(
        {
            "user": "foo",
            "live": True,
            "room_id": "42",
            "checked_at": now - 4000,
            "errors": 3,
            "last_error": "bloque: écran de contrôle",
        },
        now,
        900,
    )
    assert state == "à re-vérifier"
    assert "TikTok ne répond pas" in detail


def test_diagnostic_explains_a_control_page():
    from livealert.gui import Window, _probe_verdict

    info = {
        "pseudo": "pasteurmennard",
        "url": "https://www.tiktok.com/@pasteurmennard/live",
        "http": 200,
        "redirection": "",
        "taille_page": 1485,
        "page_de_live": False,
        "page_de_verification": True,
        "roomId_dans_le_texte": False,
        "salle_lue": None,
        "api_live": "réponse inexploitable (code inconnu ou bloquée)",
    }
    text = Window._format_probe(None, "pasteurmennard", info)
    assert "Verdict           : TikTok refuse la requête" in text
    assert "ni « hors ligne » ni « en direct »" in text
    assert _probe_verdict(info).startswith("TikTok refuse")
