"""Tests de la chaîne de notification (LiveAlert).

Aucune notification réelle n'est envoyée : on vérifie la logique de choix,
les replis, et surtout que l'image du toast est bien un PNG (un .ico fait
échouer silencieusement les toasts Windows).
"""

import sys

import pytest

sys.path.insert(0, "live_alert")

from livealert import notifier as notifier_module  # noqa: E402
from livealert.notifier import Notifier, _one_line, _xml_escape  # noqa: E402
from livealert.settings import Config  # noqa: E402


class FakeToast:
    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.audio = None

    def set_audio(self, audio, loop=False):
        self.audio = audio

    def show(self):
        pass


class FakeAudio:
    Default = "default"
    Silent = "silent"


class FakeWinotify:
    audio = FakeAudio

    def __init__(self, fail_with_icon=False):
        self.toasts = []
        self.fail_with_icon = fail_with_icon

    def Notification(self, **kwargs):  # noqa: N802 (API de winotify)
        if self.fail_with_icon and "icon" in kwargs:
            raise RuntimeError("image refusée par Windows")
        toast = FakeToast(**kwargs)
        self.toasts.append(toast)
        return toast


@pytest.fixture
def workspace(tmp_path):
    (tmp_path / "channels.txt").write_text("@foo\n", encoding="utf-8")
    return tmp_path


def make_notifier(workspace, icon_path=None, **config_kwargs):
    result = Notifier(Config(**config_kwargs), icon_path=icon_path)
    result._paths = workspace
    return result


def test_png_is_used_as_toast_image_but_never_ico(workspace):
    png = workspace / "livealert.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n")
    ico = workspace / "livealert.ico"
    ico.write_bytes(b"\x00\x00\x01\x00")

    assert make_notifier(workspace, png)._image() == str(png)
    # Un .ico est accepté par Windows pour les icônes, pas pour les toasts :
    # mieux vaut aucune image qu'un toast qui n'apparaît jamais.
    assert make_notifier(workspace, ico)._image() == ""
    assert make_notifier(workspace, None)._image() == ""


def test_winotify_receives_the_url_to_open_on_click(workspace):
    fake = FakeWinotify()
    n = make_notifier(workspace)
    n.backend = "winotify"
    n._winotify = fake

    assert n.send("gros_creator", "match ce soir") is True
    toast = fake.toasts[0]
    assert toast.kwargs["launch"] == "https://www.tiktok.com/@gros_creator/live"
    assert "gros_creator" in toast.kwargs["title"]
    assert toast.kwargs["msg"] == "match ce soir"


def test_no_launch_when_click_opening_is_disabled(workspace):
    fake = FakeWinotify()
    n = make_notifier(workspace, open_live_on_click=False)
    n.backend = "winotify"
    n._winotify = fake

    n.send("foo")
    assert "launch" not in fake.toasts[0].kwargs


def test_a_refused_image_is_retried_without_it(workspace):
    png = workspace / "livealert.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n")
    fake = FakeWinotify(fail_with_icon=True)
    n = make_notifier(workspace, png)
    n.backend = "winotify"
    n._winotify = fake

    assert n.send("foo") is True
    assert len(fake.toasts) == 1
    assert "icon" not in fake.toasts[0].kwargs


def test_winotify_failure_falls_back_to_powershell(workspace, monkeypatch):
    class Broken:
        audio = FakeAudio

        def Notification(self, **_kwargs):
            raise OSError("winotify indisponible")

    sent = []

    def fake_powershell(headline, message, url):
        sent.append((headline, message, url))
        return True

    n = make_notifier(workspace)
    n.backend = "winotify"
    n._winotify = Broken()
    monkeypatch.setattr(n, "_send_powershell", fake_powershell)

    assert n.send("foo", "titre") is True
    assert len(sent) == 1
    assert "repli" in n.last_result


def test_everything_failing_is_reported_not_silent(workspace, monkeypatch):
    class Broken:
        audio = FakeAudio

        def Notification(self, **_kwargs):
            raise OSError("non")

    n = make_notifier(workspace)
    n.backend = "winotify"
    n._winotify = Broken()
    monkeypatch.setattr(n, "_send_powershell", lambda *_a, **_k: False)

    assert n.send("foo") is False
    assert n.last_result  # message d'erreur conservé pour le dépannage


def test_without_windows_the_log_is_the_honest_fallback(workspace):
    n = make_notifier(workspace)
    n.backend = "journal (système non Windows)"
    assert n.send_text("titre", "message") is True
    assert "journal" in n.last_result


def test_diagnose_lists_the_method_and_the_image(workspace):
    png = workspace / "livealert.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n")
    n = make_notifier(workspace, png)
    text = "\n".join(n.diagnose())
    assert "Méthode retenue" in text
    assert "Image du toast" in text
    assert str(png) in text


def test_texts_are_flattened_and_escaped():
    assert _one_line("a\n  b\tc", 50) == "a b c"
    assert _one_line("x" * 100, 10) == "x" * 10
    assert _xml_escape('<a & "b">') == "&lt;a &amp; &quot;b&quot;&gt;"


def test_powershell_silences_the_sound_when_asked(workspace, monkeypatch):
    config = Config(notification_sound=False)
    n = Notifier(config, icon_path=None)
    n.backend = "powershell"
    captured = {}

    class FakeProcess:
        returncode = 0
        stderr = ""
        stdout = ""

    def fake_run(cmd, **_kwargs):
        captured["cmd"] = cmd
        script = None
        for index, part in enumerate(cmd):
            if part == "-File":
                script = cmd[index + 1]
        captured["script"] = script
        return FakeProcess()

    monkeypatch.setattr(notifier_module.subprocess, "run", fake_run)
    assert n.send_text("titre", "message") is True
    assert captured["cmd"][0].lower().endswith("powershell.exe")
    written = notifier_module.Path(captured["script"]).read_text(encoding="utf-8-sig")
    assert 'silent="true"' in written
