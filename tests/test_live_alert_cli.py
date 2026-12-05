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
    assert "Total : 2/50" in output
    content = (workspace / "channels.txt").read_text(encoding="utf-8")
    assert "@fan_uno" in content and "@fan_dos" in content


def test_import_skips_already_known_pseudos(workspace, capsys):
    write_channels(workspace, "@fan_uno\n")
    source = workspace / "liste.txt"
    source.write_text("@fan_uno\n@fan_dos\n", encoding="utf-8")
    cli.main(["--import", str(source)])
    output = capsys.readouterr().out
    assert "1 pseudo ajouté" in output
    assert "Total : 2/50" in output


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
