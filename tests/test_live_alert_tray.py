"""Tests de l'icône et du menu de la zone de notification (LiveAlert).

La plateforme Windows n'étant pas disponible ici, pystray est remplacé par un
doublure qui enregistre les appels. Cela vérifie la construction du menu, le
câblage des rappels et le déclenchement des notifications.
"""

import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "live_alert"))

from livealert import settings  # noqa: E402
from livealert.icon import make_icon, write_ico  # noqa: E402
from livealert.monitor import ChannelState, Monitor  # noqa: E402


class FakeMenuItem:
    def __init__(
        self,
        text,
        action,
        checked=None,
        radio=False,
        default=False,
        visible=True,
        enabled=True,
    ):
        self.text = text
        self.action = action
        self.checked = checked
        self.default = default
        self.enabled = enabled


class FakeMenu:
    SEPARATOR = FakeMenuItem("- - - -", None)

    def __init__(self, *items):
        self.items = list(items)

    def resolve(self):
        """Applique la règle pystray : un seul élément appelable = générateur."""
        if len(self.items) == 1 and not isinstance(self.items[0], FakeMenuItem):
            if callable(self.items[0]):
                return list(self.items[0]())
        return self.items


class FakeIcon:
    instances = []

    def __init__(self, name, icon, title, menu):
        self.name = name
        self.icon = icon
        self.title = title
        self.menu = menu
        self.visible = False
        self.stopped = False
        self.menu_updates = 0
        FakeIcon.instances.append(self)

    def update_menu(self):
        self.menu_updates += 1

    def run(self, setup=None):
        if setup:
            setup(self)
        return self

    def stop(self):
        self.stopped = True


def install_fake_pystray(monkeypatch):
    module = types.ModuleType("pystray")
    module.MenuItem = FakeMenuItem
    module.Menu = FakeMenu
    module.Icon = FakeIcon
    monkeypatch.setitem(sys.modules, "pystray", module)
    FakeIcon.instances = []
    return module


class FakeNotifier:
    def __init__(self):
        self.sent = []

    def send(self, user, title=None):
        self.sent.append((user, title))
        return True

    def test(self):
        return True


class FakeDetector:
    def check(self, user):
        from livealert.detector import LiveStatus

        return LiveStatus(user=user, live=False)


def make_monitor(tmp_path, monkeypatch, channels=("foo", "bar")):
    (tmp_path / "channels.txt").write_text("\n".join(channels), encoding="utf-8")
    monkeypatch.setattr(settings, "app_dir", lambda: tmp_path)
    monitor = Monitor(
        settings.Config(),
        FakeDetector(),
        state_file=tmp_path / "state.json",
        channels_file=tmp_path / "channels.txt",
        sleeper=lambda _seconds: None,
    )
    monitor.reload_channels(force=True)
    return monitor


def test_make_icon_is_a_colored_square():
    image = make_icon("live")
    assert image.size == (64, 64)
    assert image.mode == "RGBA"
    assert image.getpixel((10, 32))[3] == 255  # zone colorée opaque


def test_write_ico_creates_a_real_icon_file(tmp_path):
    path = tmp_path / "livealert.ico"
    assert write_ico(path) is True
    assert path.exists()
    assert path.read_bytes()[:4] == b"\x00\x00\x01\x00"


def test_tray_builds_menu_and_updates_icon(tmp_path, monkeypatch):
    module = install_fake_pystray(monkeypatch)
    from livealert import tray

    monitor = make_monitor(tmp_path, monkeypatch)
    notifier = FakeNotifier()

    tray.run(monitor, notifier)

    icon = FakeIcon.instances[0]
    assert icon.visible is True
    texts = [item.text for item in icon.menu.items]
    assert "Vérifier maintenant" in texts
    assert "Quitter" in texts
    # Le texte d'état est calculé à l'affichage (callable).
    header = icon.menu.items[0]
    assert callable(header.text)
    assert "pseudo" in header.text(header)
    assert module  # pystray simulé utilisé


def test_live_submenu_lists_live_creators(tmp_path, monkeypatch):
    install_fake_pystray(monkeypatch)
    from livealert import tray

    monitor = make_monitor(tmp_path, monkeypatch)
    monitor.states["foo"] = ChannelState(live=True, room_id="42")
    monitor.states["bar"] = ChannelState(live=True, room_id="43")

    tray.run(monitor, FakeNotifier())

    icon = FakeIcon.instances[0]
    submenu = icon.menu.items[1].action
    labels = [item.text for item in submenu.resolve()]
    assert labels == ["Ouvrir @foo", "Ouvrir @bar"]
    # Un seul élément par défaut : le clic simple sur l'icône reste prévisible.
    assert [item.default for item in submenu.resolve()] == [True, False]


def test_live_submenu_handles_nobody_live(tmp_path, monkeypatch):
    install_fake_pystray(monkeypatch)
    from livealert import tray

    monitor = make_monitor(tmp_path, monkeypatch)
    tray.run(monitor, FakeNotifier())

    icon = FakeIcon.instances[0]
    submenu = icon.menu.items[1].action
    items = submenu.resolve()
    assert [item.text for item in items] == ["Personne en direct"]
    assert items[0].enabled is False


def test_tray_registers_a_refresh_hook(tmp_path, monkeypatch):
    install_fake_pystray(monkeypatch)
    from livealert import tray

    monitor = make_monitor(tmp_path, monkeypatch)
    hooks = []
    tray.build_icon(monitor, FakeNotifier(), hooks=hooks)
    # L'icône ne s'occupe plus des notifications : elle s'abonne aux
    # rafraîchissements, et c'est le moniteur qui prévient.
    assert len(hooks) == 1
    assert callable(hooks[0])


def test_tray_offers_a_way_back_to_the_window(tmp_path, monkeypatch):
    install_fake_pystray(monkeypatch)
    from livealert import tray

    monitor = make_monitor(tmp_path, monkeypatch)
    opened = []
    tray.build_icon(monitor, FakeNotifier(), open_window=lambda: opened.append(True))

    icon = FakeIcon.instances[0]
    item = next(item for item in icon.menu.items if item.text == "Ouvrir la fenêtre")
    item.action(icon, item)
    assert opened == [True]


def test_quit_stops_monitor_and_icon(tmp_path, monkeypatch):
    install_fake_pystray(monkeypatch)
    from livealert import tray

    monitor = make_monitor(tmp_path, monkeypatch)
    tray.run(monitor, FakeNotifier())

    icon = FakeIcon.instances[0]
    quit_item = next(item for item in icon.menu.items if item.text == "Quitter")
    quit_item.action(icon, quit_item)
    assert icon.stopped is True
    assert monitor._stop.is_set()
