"""Tests de la détection LIVE (LiveAlert), avec des réponses TikTok simulées."""

import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "live_alert"))

from livealert.detector import LiveDetector, parse_live_room  # noqa: E402
from livealert.settings import Config  # noqa: E402


class FakeResponse:
    def __init__(self, status_code=200, text="", data=None, headers=None):
        self.status_code = status_code
        self.text = text
        self._data = data
        self.headers = headers or {}

    def json(self):
        if self._data is None:
            raise ValueError("pas de JSON")
        return self._data


class FakeSession:
    """Session HTTP simulée : associe un fragment d'URL à une réponse."""

    def __init__(self, routes):
        self.routes = routes
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append(url)
        # Le fragment le plus long gagne ("...?sign=1" avant "...").
        for fragment in sorted(self.routes, key=len, reverse=True):
            if fragment in url:
                response = self.routes[fragment]
                if isinstance(response, Exception):
                    raise response
                return response
        raise AssertionError(f"URL inattendue : {url}")


REHYDRATION = (
    '<html><script id="__UNIVERSAL_DATA_FOR_REHYDRATION__" type="application/json">'
    '{"__DEFAULT_SCOPE__":{"webapp.user-detail":{"liveRoom":'
    '{"roomId":"7461234567890123456","status":2,"title":"Gros match ce soir",'
    '"streamData":{"pull_data":{"x":1}},"owner":{"display_id":"foo"}}}}}'
    "</script></html>"
)

OFFLINE_ROOM = (
    '<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__" type="application/json">'
    '{"liveRoom":{"roomId":"7461234567890123456","status":4,'
    '"title":"Vieille rediff","owner":{"display_id":"foo"}}}'
    "</script>"
)


def build_detector(routes, **config_kwargs):
    options = {
        "use_tikrec_fallback": False,
        "request_delay_seconds": 0,
        "request_delay_jitter_seconds": 0,
    }
    options.update(config_kwargs)
    config = Config(**options)
    session = FakeSession(routes)
    return LiveDetector(config, session=session), session


def test_redirect_to_profile_means_offline():
    detector, _ = build_detector(
        {
            "/@foo/live": FakeResponse(
                302, headers={"Location": "https://www.tiktok.com/@foo"}
            )
        }
    )
    status = detector.check("foo")
    assert status.ok
    assert status.live is False


def test_redirect_to_live_feed_means_login_required():
    detector, _ = build_detector(
        {
            "/@foo/live": FakeResponse(
                302, headers={"Location": "https://www.tiktok.com/live?enter_from=x"}
            )
        }
    )
    status = detector.check("foo")
    assert status.ok is False
    assert status.kind == "pays"


def test_live_page_detected_without_extra_request():
    detector, session = build_detector({"/@foo/live": FakeResponse(200, REHYDRATION)})
    status = detector.check("foo")
    assert status.live is True
    assert status.room_id == "7461234567890123456"
    assert status.title == "Gros match ce soir"
    assert status.method == "page"
    # Une seule requête : aucune confirmation nécessaire.
    assert len(session.calls) == 1


def test_ended_room_is_offline():
    detector, _ = build_detector({"/@foo/live": FakeResponse(200, OFFLINE_ROOM)})
    status = detector.check("foo")
    assert status.ok
    assert status.live is False


def test_partial_page_is_confirmed_by_check_alive():
    page = '... "roomId":"7461234567890123456" ...'
    detector, session = build_detector(
        {
            "/@foo/live": FakeResponse(200, page),
            "check_alive": FakeResponse(200, data={"data": [{"alive": True}]}),
        }
    )
    status = detector.check("foo")
    assert status.live is True
    assert any("check_alive" in url for url in session.calls)


def test_check_alive_false_keeps_user_offline():
    page = '... "roomId":"7461234567890123456" ...'
    detector, _ = build_detector(
        {
            "/@foo/live": FakeResponse(200, page),
            "check_alive": FakeResponse(200, data={"data": [{"alive": False}]}),
        }
    )
    assert detector.check("foo").live is False


def test_profile_page_without_room_is_offline():
    detector, _ = build_detector(
        {"/@foo/live": FakeResponse(200, "<html>profil normal</html>")}
    )
    status = detector.check("foo")
    assert status.ok
    assert status.live is False


def test_waf_page_falls_back_to_tikrec():
    detector, session = build_detector(
        {
            "/@foo/live": FakeResponse(200, "<html>Please wait a moment...</html>"),
            "api/sign": FakeResponse(
                200, data={"signed_path": "/api/signed?token=abc"}
            ),
            "token=abc": FakeResponse(
                200, data={"data": {"user": {"roomId": "7461234567890123456"}}}
            ),
            "check_alive": FakeResponse(200, data={"data": [{"alive": True}]}),
        },
        use_tikrec_fallback=True,
    )
    status = detector.check("foo")
    assert status.live is True
    assert status.method == "tikrec"
    assert any("tikrec.com" in url for url in session.calls)


def test_tikrec_missing_room_id_means_offline():
    detector, _ = build_detector(
        {
            "/@foo/live": FakeResponse(403),
            "api/sign": FakeResponse(
                200, data={"signed_path": "/api/signed?token=abc"}
            ),
            "token=abc": FakeResponse(200, data={"data": {"user": {"roomId": None}}}),
        },
        use_tikrec_fallback=True,
    )
    status = detector.check("foo")
    assert status.ok
    assert status.live is False


def test_tikrec_circuit_breaker_after_two_failures():
    detector, session = build_detector(
        {
            "/@foo/live": FakeResponse(403),
            "api/sign": FakeResponse(500),
        },
        use_tikrec_fallback=True,
    )
    detector.check("foo")
    detector.check("foo")
    assert detector._tikrec_available() is False
    calls_before = len(session.calls)
    detector.check("foo")
    # Le disjoncteur ouvert évite de nouvelles requêtes vers tikrec.
    assert not any("api/sign" in url for url in session.calls[calls_before:])


def test_network_error_becomes_error_status():
    detector, _ = build_detector(
        {"/@foo/live": ConnectionError("cable debranche")},
        use_tikrec_fallback=False,
    )
    status = detector.check("foo")
    assert status.ok is False
    assert status.live is False
    assert status.kind == "reseau"
    assert "cable" in status.error


def test_http_403_is_reported_as_blocked():
    detector, _ = build_detector({"/@foo/live": FakeResponse(403)})
    status = detector.check("foo")
    assert status.kind == "bloque"


def test_parse_live_room_handles_empty_input():
    assert parse_live_room("") is None
    assert parse_live_room("<html>rien</html>") is None


def test_probe_reports_what_the_page_contains():
    detector, _ = build_detector(
        {
            "/@foo/live": FakeResponse(200, REHYDRATION),
            "check_alive": FakeResponse(200, data={"data": [{"alive": True}]}),
        }
    )
    info = detector.probe("foo")
    assert info["http"] == 200
    assert info["page_de_live"] is True
    assert info["page_de_verification"] is False
    assert info["salle_lue"]["room_id"] == "7461234567890123456"
    assert info["check_alive"] is True


def test_probe_reports_network_failure_without_raising():
    detector, _ = build_detector({"/@foo/live": ConnectionError("pas de reseau")})
    info = detector.probe("foo")
    assert "erreur" in info
    assert "pas de reseau" in info["erreur"]


def test_probe_flags_verification_page():
    detector, _ = build_detector(
        {"/@foo/live": FakeResponse(200, "<html>Please wait ...</html>")}
    )
    info = detector.probe("foo")
    assert info["page_de_verification"] is True
