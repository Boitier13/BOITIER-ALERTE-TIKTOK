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
