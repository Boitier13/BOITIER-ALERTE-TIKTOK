"""Tests des réglages et de la lecture de channels.txt (LiveAlert)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "live_alert"))

from livealert.settings import (  # noqa: E402
    Config,
    extract_usernames,
    load_config,
    normalize_channels,
)


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("@charlidamelio", ["charlidamelio"]),
        ("charlidamelio", ["charlidamelio"]),
        ("  https://www.tiktok.com/@tiktok  ", ["tiktok"]),
        ("https://www.tiktok.com/@tiktok/live", ["tiktok"]),
        ("https://www.tiktok.com/@a.b_c/live?lang=fr", ["a.b_c"]),
        ("Regarde @fan_1 et @fan_2 !", ["fan_1", "fan_2"]),
    ],
)
def test_normalize_accepts_common_forms(raw, expected):
    listing = normalize_channels(raw)
    assert listing.channels == expected


def test_normalize_reads_url_and_mentions_on_the_same_line():
    listing = normalize_channels("Voir https://www.tiktok.com/@fan_uno et @fan_dos")
    assert listing.channels == ["fan_uno", "fan_dos"]


def test_normalize_ignores_comments_and_blanks():
    text = "# un commentaire\n\n   \n@vrai_pseudo\n"
    assert normalize_channels(text).channels == ["vrai_pseudo"]


def test_normalize_deduplicates_case_insensitively():
    listing = normalize_channels("@Foo\n@foo\nhttps://www.tiktok.com/@FOO")
    assert listing.channels == ["Foo"]


def test_normalize_skips_reserved_url_paths_but_keeps_explicit_names():
    # "tiktok.com/live" est une page, pas un pseudo ; "@video" en est un.
    listing = normalize_channels("https://www.tiktok.com/live\n@video\nlive")
    assert listing.channels == ["video"]


def test_normalize_reports_short_links_as_ignored():
    listing = normalize_channels("https://vm.tiktok.com/ZMabc123/")
    assert listing.channels == []
    assert listing.ignored == ["https://vm.tiktok.com/ZMabc123/"]


def test_normalize_enforces_max_channels():
    text = "\n".join(f"@pseudo_{index}" for index in range(60))
    listing = normalize_channels(text, max_channels=50)
    assert len(listing.channels) == 50
    assert listing.truncated == 10


def test_min_interval_keeps_requests_polite():
    config = Config(request_delay_seconds=1.0, request_delay_jitter_seconds=1.0)
    # 50 pseudos : au moins une minute et demie entre deux tours.
    assert config.min_interval_seconds(50) >= 90


def test_effective_interval_never_below_minimum():
    config = Config(check_interval_seconds=30)
    assert config.effective_interval(40) == config.min_interval_seconds(40)
    assert config.effective_interval(0) >= 30


def test_load_config_creates_file_with_defaults(tmp_path):
    path = tmp_path / "config.json"
    config = load_config(path)
    assert path.exists()
    assert config.check_interval_seconds == 180
    assert "check_interval_seconds" in path.read_text(encoding="utf-8")


def test_load_config_keeps_user_values_and_fixes_types(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(
        '{"check_interval_seconds": "300", "notification_sound": false}',
        encoding="utf-8",
    )
    config = load_config(path)
    assert config.check_interval_seconds == 300
    assert config.notification_sound is False


def test_load_config_survives_broken_json(tmp_path):
    path = tmp_path / "config.json"
    path.write_text("{ceci n'est pas du json", encoding="utf-8")
    config = load_config(path)
    assert isinstance(config, Config)
    assert config.max_channels == Config().max_channels


def test_extract_usernames_from_tiktok_json_export():
    export = """
    {
      "Your Activity": {
        "Following": [
          {"userName": "fan_uno", "date": "2024-01-01"},
          {"userName": "Fan.Dos", "date": "2024-02-02"}
        ]
      }
    }
    """
    listing = extract_usernames(export)
    assert listing.channels == ["fan_uno", "Fan.Dos"]


def test_extract_usernames_from_json_with_unique_id():
    export = '{"data": [{"uniqueId": "charlidamelio"}, {"uniqueId": "tiktok"}]}'
    assert extract_usernames(export).channels == ["charlidamelio", "tiktok"]


def test_extract_usernames_ignores_display_names_in_json():
    export = '{"userName": "vrai_pseudo", "nickName": "Mon Beau Nom Affiché"}'
    # Le nom affiché (avec un espace) ne doit jamais devenir un pseudo.
    assert extract_usernames(export).channels == ["vrai_pseudo"]


def test_extract_usernames_falls_back_to_text_when_json_is_broken():
    broken = '{"userName": "abc"'
    assert extract_usernames(broken).channels == []


def test_extract_usernames_reads_plain_copied_page():
    page = "https://www.tiktok.com/@fan_uno\nFan Uno\n@fan_dos\n"
    assert extract_usernames(page).channels == ["fan_uno", "fan_dos"]


def test_extract_usernames_from_plain_list_of_handles():
    export = '{"Following": ["fan_uno", "Fan.Dos"], "Follower": ["quelquun"]}'
    # Les abonnés ("Follower") ne doivent pas prendre de place.
    assert extract_usernames(export).channels == ["fan_uno", "Fan.Dos"]


def test_extract_usernames_handles_capitalised_export_keys():
    # L'export TikTok utilise parfois "UserName" avec des majuscules.
    export = '{"Profile Map": {"UserName": "mon_compte"}, "Following": [{"UserName": "fan_uno"}]}'
    # Seuls les comptes suivis sont retenus (pas son propre compte).
    assert extract_usernames(export).channels == ["fan_uno"]


def test_extract_usernames_refuses_followers_only_export():
    # Mieux vaut zéro pseudo qu'une liste de gens qui nous suivent.
    export = '{"Follower": [{"UserName": "un_abonne"}]}'
    assert extract_usernames(export).channels == []


def test_extract_usernames_never_mixes_followers_with_following():
    export = (
        '{"Following": [{"UserName": "suivi_1"}],'
        ' "Follower": [{"UserName": "abonne_1"}, {"UserName": "abonne_2"}]}'
    )
    assert extract_usernames(export).channels == ["suivi_1"]


def test_extract_usernames_from_nested_following_lists():
    export = '{"data": {"followingList": [{"uniqueId": "a_b"}, {"uniqueId": "c_d"}]}}'
    assert extract_usernames(export).channels == ["a_b", "c_d"]


def test_notify_on_start_setting_survives_a_save(tmp_path):
    """La case « LIVE déjà en cours » doit être relue au démarrage suivant."""
    from livealert.settings import save_config

    path = tmp_path / "config.json"
    save_config(Config(notify_on_start_if_live=False), path)
    assert load_config(path).notify_on_start_if_live is False

    save_config(Config(notify_on_start_if_live=True), path)
    assert load_config(path).notify_on_start_if_live is True


def test_alert_cooldown_is_coerced_to_int(tmp_path):
    path = tmp_path / "config.json"
    path.write_text('{"alert_cooldown_hours": "3"}', encoding="utf-8")
    config = load_config(path)
    assert config.alert_cooldown_hours == 3
    assert isinstance(config.alert_cooldown_hours, int)


def test_old_default_cap_is_raised_to_80(tmp_path):
    """config.json de la 1.2.x : max_channels 50 resté par défaut -> 80."""
    path = tmp_path / "config.json"
    path.write_text('{"max_channels": 50}', encoding="utf-8")
    config = load_config(path)
    assert config.max_channels == 80
    assert config.config_version == 2


def test_a_deliberate_small_cap_is_kept(tmp_path):
    """Une valeur choisie exprès (10) ne doit pas être écrasée."""
    path = tmp_path / "config.json"
    path.write_text('{"max_channels": 10}', encoding="utf-8")
    config = load_config(path)
    assert config.max_channels == 10
    assert config.config_version == 2


def test_a_custom_cap_on_a_recent_config_is_kept(tmp_path):
    path = tmp_path / "config.json"
    path.write_text('{"config_version": 2, "max_channels": 120}', encoding="utf-8")
    assert load_config(path).max_channels == 120
