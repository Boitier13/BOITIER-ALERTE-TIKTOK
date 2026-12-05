"""Tests de la boucle de surveillance et des alertes (LiveAlert)."""

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "live_alert"))

from livealert.detector import LiveStatus  # noqa: E402
from livealert.monitor import Monitor  # noqa: E402
from livealert.settings import Config  # noqa: E402


class StubDetector:
    """Détecteur simulé : renvoie les statuts préparés, dans l'ordre."""

    def __init__(self, script):
        self.script = list(script)
        self.checked = []

    def check(self, user):
        self.checked.append(user)
        if not self.script:
            return LiveStatus(user=user, live=False)
        return self.script.pop(0)

    def pause_between(self):
        pass


def make_monitor(tmp_path, script, channels=("foo",), **config_kwargs):
    channels_file = tmp_path / "channels.txt"
    channels_file.write_text("\n".join(channels) + "\n", encoding="utf-8")
    state_file = tmp_path / "state.json"
    config = Config(**config_kwargs)
    detector = StubDetector(script)
    alerts = []
    monitor = Monitor(
        config,
        detector,
        on_live=alerts.append,
        state_file=state_file,
        channels_file=channels_file,
        sleeper=lambda _seconds: None,
    )
    return monitor, detector, alerts, state_file


def live(user="foo", room="111"):
    return LiveStatus(user=user, live=True, room_id=room)


def offline(user="foo"):
    return LiveStatus(user=user, live=False)


def test_alert_sent_once_when_user_goes_live(tmp_path):
    monitor, _, alerts, _ = make_monitor(tmp_path, [live(), live(), live()])

    monitor.check_all_once()
    monitor.check_all_once()
    monitor.check_all_once()

    assert len(alerts) == 1
    assert alerts[0].user == "foo"


def test_alert_again_when_a_new_live_starts(tmp_path):
    monitor, _, alerts, _ = make_monitor(
        tmp_path, [live(room="111"), offline(), live(room="222")]
    )
    monitor.check_all_once()
    monitor.check_all_once()
    monitor.check_all_once()
    assert [status.room_id for status in alerts] == ["111", "222"]


def test_no_new_alert_when_room_id_changes_while_live(tmp_path):
    monitor, _, alerts, _ = make_monitor(tmp_path, [live(room="111"), live(room="111")])
    monitor.check_all_once()
    monitor.check_all_once()
    assert len(alerts) == 1


def test_errors_do_not_change_state_and_do_not_alert(tmp_path):
    monitor, _, alerts, _ = make_monitor(
        tmp_path,
        [
            live(),
            LiveStatus(user="foo", live=False, error="panne", kind="reseau"),
        ],
    )
    monitor.check_all_once()
    monitor.check_all_once()
    assert len(alerts) == 1
    # L'état « en direct » est conservé malgré l'erreur.
    assert monitor.states["foo"].live is True
    assert monitor.states["foo"].errors == 1


def test_state_survives_restart_without_duplicate_alert(tmp_path):
    monitor, _, alerts, state_file = make_monitor(tmp_path, [live(room="111")])
    monitor.check_all_once()
    assert state_file.exists()
    saved = json.loads(state_file.read_text(encoding="utf-8"))
    assert saved["channels"]["foo"]["room_id"] == "111"

    # Nouveau démarrage : le LIVE en cours ne doit pas renotifier.
    monitor2, _, alerts2, _ = make_monitor(tmp_path, [live(room="111")])
    monitor2.check_all_once()
    assert alerts2 == []


def test_reset_state_forgets_everything(tmp_path):
    monitor, _, _, _ = make_monitor(tmp_path, [live()])
    monitor.check_all_once()
    monitor.reset_state()
    assert monitor.states == {}


def test_channels_file_is_relaod_without_restart(tmp_path):
    monitor, _, _, _ = make_monitor(tmp_path, [live("foo"), live("bar")])
    monitor.check_all_once()
    assert monitor.channels == ["foo"]

    (tmp_path / "channels.txt").write_text("@foo\n@bar\n", encoding="utf-8")
    monitor.check_all_once()
    assert monitor.channels == ["foo", "bar"]


def test_max_channels_is_respected(tmp_path):
    channels = [f"pseudo{index}" for index in range(5)]
    monitor, _, _, _ = make_monitor(
        tmp_path,
        [live(channel) for channel in channels],
        channels=channels,
        max_channels=3,
    )
    monitor.reload_channels(force=True)
    assert len(monitor.channels) == 3
    assert monitor.truncated == 2


def blocked(user="foo"):
    return LiveStatus(user=user, live=False, error="waf", kind="bloque")


def test_one_block_does_not_stop_the_cycle(tmp_path):
    """Un blocage de TikTok ne doit plus laisser les autres pseudos sans contrôle."""
    monitor, detector, alerts, _ = make_monitor(
        tmp_path, [blocked("foo"), live("bar")], channels=("foo", "bar")
    )
    summary = monitor.check_all_once()

    assert summary.blocked is True
    assert summary.checked == 2
    assert detector.checked == ["foo", "bar"]
    # le pseudo suivant est passé après une pause, et il a bien été notifié
    assert monitor.states["bar"].live is True
    assert [s.user for s in alerts] == ["bar"]


def test_the_cycle_stops_after_four_blocks_in_a_row(tmp_path):
    from livealert.monitor import MAX_BLOCKS_PER_CYCLE

    channels = tuple(f"u{i}" for i in range(8))
    monitor, detector, _, _ = make_monitor(
        tmp_path, [blocked(f"u{i}") for i in range(8)], channels=channels
    )
    summary = monitor.check_all_once()

    assert summary.checked == MAX_BLOCKS_PER_CYCLE
    assert detector.checked == list(channels[:MAX_BLOCKS_PER_CYCLE])


def test_next_cycle_starts_with_the_names_never_checked(tmp_path):
    channels = ("u0", "u1", "u2", "u3", "u4")
    script = [blocked(f"u{i}") for i in range(4)]
    monitor, detector, _, _ = make_monitor(tmp_path, script, channels=channels)
    monitor.check_all_once()
    assert detector.checked == ["u0", "u1", "u2", "u3"]

    # Tour suivant : on reprend juste après, donc u4 d'abord.
    monitor.detector.script = [
        LiveStatus(user=user, live=False) for user in ("u4", "u0", "u1", "u2", "u3")
    ]
    detector.checked.clear()
    monitor.check_all_once()
    assert detector.checked[0] == "u4"
    assert sorted(detector.checked) == sorted(channels)


def test_summary_counts_live_and_errors(tmp_path):
    script = [
        live("foo"),
        LiveStatus(user="bar", live=False, error="x", kind="reseau"),
    ]
    monitor, _, _, _ = make_monitor(tmp_path, script, channels=("foo", "bar"))
    summary = monitor.check_all_once()
    assert summary.checked == 2
    assert summary.live == ["foo"]
    assert summary.errors == 1


def test_empty_channel_list_is_harmless(tmp_path):
    monitor, detector, _, _ = make_monitor(tmp_path, [], channels=())
    summary = monitor.check_all_once()
    assert summary.checked == 0
    assert detector.checked == []
    assert monitor.status_line().startswith("0 pseudo")


def test_pause_and_resume_toggle_state(tmp_path):
    monitor, _, _, _ = make_monitor(tmp_path, [])
    assert monitor.is_paused is False
    assert monitor.toggle_pause() is True
    assert "pause" in monitor.status_line().lower()
    assert monitor.toggle_pause() is False


def test_status_line_lists_live_users(tmp_path):
    monitor, _, _, _ = make_monitor(
        tmp_path, [live("foo"), live("bar")], channels=("foo", "bar")
    )
    monitor.check_all_once()
    line = monitor.status_line()
    assert "2 en LIVE" in line
    assert "@bar" in line


def test_live_users_ignores_channels_removed_from_list(tmp_path):
    monitor, _, _, _ = make_monitor(tmp_path, [live("foo")], channels=("foo",))
    monitor.check_all_once()
    (tmp_path / "channels.txt").write_text("@autre\n", encoding="utf-8")
    monitor.reload_channels(force=True)
    assert monitor.live_users() == []


def write_state(path, user, room, alerted_at=None):
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "channels": {
                    user: {
                        "live": True,
                        "room_id": room,
                        "title": "en cours",
                        "since": 1000.0,
                        "alerted_at": alerted_at,
                    }
                },
            }
        ),
        encoding="utf-8",
    )


def make_monitor_after_state(tmp_path, alerted_at, **config_kwargs):
    """Écrit l'état sur disque AVANT de démarrer (comme un vrai redémarrage)."""
    write_state(tmp_path / "state.json", "foo", "111", alerted_at=alerted_at)
    return make_monitor(tmp_path, [live(room="111")], **config_kwargs)


def test_startup_alerts_about_a_live_already_in_progress(tmp_path):
    # Cas typique : on démarre l'app alors que le créateur est déjà en direct.
    monitor, _, alerts, _ = make_monitor_after_state(tmp_path, alerted_at=None)
    monitor.check_all_once()
    assert len(alerts) == 1


def test_startup_does_not_repeat_a_recent_alert(tmp_path):
    monitor, _, alerts, _ = make_monitor_after_state(
        tmp_path, alerted_at=time.time() - 60
    )
    monitor.check_all_once()
    assert alerts == []


def test_startup_alerts_again_after_the_cooldown(tmp_path):
    monitor, _, alerts, _ = make_monitor_after_state(
        tmp_path, alerted_at=time.time() - 24 * 3600
    )
    monitor.check_all_once()
    assert len(alerts) == 1


def test_startup_silence_can_be_disabled(tmp_path):
    monitor, _, alerts, _ = make_monitor_after_state(
        tmp_path, alerted_at=None, notify_on_start_if_live=False
    )
    monitor.check_all_once()
    assert alerts == []


def test_second_cycle_does_not_realert_the_same_live(tmp_path):
    monitor, _, alerts, _ = make_monitor(tmp_path, [live(room="111")])
    monitor.check_all_once()  # premier tour : alerte
    monitor.check_all_once()  # deuxième tour : silence
    assert len(alerts) == 1


def test_snapshot_describes_every_channel(tmp_path):
    monitor, _, _, _ = make_monitor(
        tmp_path, [live("foo", room="42"), offline("bar")], channels=("foo", "bar")
    )
    monitor.check_all_once()
    rows = {row["user"]: row for row in monitor.snapshot()}
    assert rows["foo"]["live"] is True
    assert rows["foo"]["room_id"] == "42"
    assert rows["bar"]["live"] is False


# -- fraîcheur de l'état : date du dernier contrôle réussi ----------------


def test_successful_check_stamps_checked_at():
    from livealert.monitor import ChannelState

    state = ChannelState()
    assert state.checked_at is None
    assert state.to_dict()["checked_at"] is None
    restored = ChannelState.from_dict({"live": True, "checked_at": 1234.5})
    assert restored.checked_at == 1234.5


def test_timestamp_survives_a_restart():
    from livealert.monitor import ChannelState

    state = ChannelState.from_dict(
        {"live": True, "room_id": "42", "checked_at": 1_700_000_000.0}
    )
    assert state.to_dict()["checked_at"] == 1_700_000_000.0
    assert state.to_dict()["room_id"] == "42"


def test_snapshot_exposes_checked_at(tmp_path):
    monitor, _detector, _alerts, _state = make_monitor(
        tmp_path,
        [live(), LiveStatus(user="bar", live=False, error="Timeout", kind="reseau")],
        channels=("foo", "bar"),
    )
    assert monitor.progress_line() is None
    monitor.check_all_once()

    rows = {row["user"]: row for row in monitor.snapshot()}
    assert rows["foo"]["live"] is True
    assert rows["foo"]["checked_at"] is not None
    # l'erreur ne rafraîchit pas la date : l'écran pourra dire « à re-vérifier »
    assert rows["bar"]["checked_at"] is None
    assert rows["bar"]["errors"] >= 1


def test_progress_line_replaces_the_countdown_during_a_cycle(tmp_path):
    monitor, _detector, _alerts, _state = make_monitor(tmp_path, [offline()])
    monitor.next_cycle_at = time.time() + 120
    assert monitor.next_check_in() is not None

    monitor.in_cycle = True
    monitor.cycle_total = 54
    monitor.cycle_index = 12
    assert monitor.next_check_in() is None  # plus de « 0 min 00 s » figé
    assert monitor.progress_line() == "vérification en cours : 12 sur 54"

    monitor.in_cycle = False
    assert monitor.progress_line() is None
