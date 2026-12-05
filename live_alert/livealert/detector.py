"""Détection du statut LIVE d'un pseudo TikTok.

Deux méthodes, dans cet ordre :

1. Méthode "page" (par défaut) — une seule requête : on charge
   ``https://www.tiktok.com/@pseudo/live`` sans suivre les redirections.
   TikTok renvoie 302 vers le profil quand le créateur n'est pas en direct ;
   quand il est en direct, la page contient les données du LIVE (roomId,
   status, titre, adresses du flux). Aucun service tiers, aucune clé.

2. Méthode "tikrec" (secours) — reprise de la logique du projet d'origine :
   tikrec.com renvoie une adresse signée, dont on lit le roomId, puis on
   interroge ``webcast/room/check_alive``. Utilisée seulement si la méthode 1
   échoue (blocage WAF, page illisible), avec un disjoncteur pour ne pas
   marteler un service gratuit.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from urllib.parse import urljoin

from livealert import http as http_layer
from livealert.logbook import get_logger
from livealert.settings import Config, cookies_path

BASE_URL = "https://www.tiktok.com"
WEBCAST_URL = "https://webcast.tiktok.com"
TIKREC_API = "https://tikrec.com"

# Statuts de salle considérés "en direct" (identiques au projet d'origine).
ACTIVE_STATUSES = {"2", "3"}

PAGE_TIMEOUT = (8, 15)
API_TIMEOUT = (6, 10)

# Une vraie fiche TikTok pèse des dizaines de Ko. En dessous, c'est un écran
# de contrôle ou une réponse vide : cela ne prouve pas que le créateur est
# hors ligne (c'est l'erreur qui faisait annoncer « hors ligne » à tort).
MIN_PAGE_BYTES = 30_000

# Marqueurs des pages de blocage / vérification de TikTok.
WAF_MARKERS = (
    "please wait",
    "verify to continue",
    "captcha-delivery",
    "access denied",
    "unusual traffic",
)

_REHYDRATION_RE = re.compile(
    r'<script[^>]+id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>',
    re.DOTALL,
)
_ROOM_ID_RE = re.compile(r'"roomId"\s*:\s*"?(\d{8,})"?')
_STATUS_RE = re.compile(r'"status"\s*:\s*"?(\d{1,2})"?')
# Ancien repère « ce LIVE est terminé » : retiré. TikTok embarque ses
# traductions dans chaque page, si bien que la chaîne « live has ended »
# apparaît même sur un LIVE en cours — d'où des « hors ligne » à tort. Le
# statut de la salle et l'API de confirmation suffisent.

# Paramètres de l'API web qui donne la salle LIVE courante d'un pseudo
# (c'est l'appel que fait le lecteur du site). Aucune clé, aucun cookie.
API_LIVE_PARAMS = {
    "aid": "1988",
    "app_name": "tiktok_web",
    "device_platform": "web_pc",
    "channel": "tiktok_web",
    "browser_language": "fr-FR",
    "browser_name": "Mozilla",
    "browser_online": "true",
    "browser_platform": "Win32",
    "cookie_enabled": "true",
    "focus_state": "true",
    "from_page": "user",
    "history_len": "3",
    "is_fullscreen": "false",
    "is_page_visible": "true",
    "language": "fr",
    "os": "windows",
    "webcast_language": "fr",
}


class DetectorError(Exception):
    """État inconnu : on ne notifie pas, on réessaiera au tour suivant."""

    kind = "erreur"


class WafBlocked(DetectorError):
    """TikTok demande une vérification ou limite l'adresse IP."""

    kind = "bloque"


class CountryBlocked(DetectorError):
    """TikTok exige une connexion (pays restreint ou compte privé)."""

    kind = "pays"


class NetworkFailure(DetectorError):
    """Problème réseau, HTTP, ou page incompréhensible."""

    kind = "reseau"


@dataclass
class LiveStatus:
    """Résultat d'une vérification pour un pseudo."""

    user: str
    live: bool = False
    room_id: str | None = None
    title: str | None = None
    method: str = "page"
    error: str | None = None
    kind: str = ""

    @property
    def ok(self) -> bool:
        return self.error is None


def _iter_dicts(node, depth: int = 0):
    """Parcourt récursivement un JSON pour trouver les objets."""
    if depth > 14:
        return
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _iter_dicts(value, depth + 1)
    elif isinstance(node, list):
        for value in node:
            yield from _iter_dicts(value, depth + 1)


def _clean_title(value) -> str | None:
    if not isinstance(value, str):
        return None
    title = " ".join(value.split())
    return title[:120] or None


def _owner_of(node: dict) -> str:
    owner = node.get("owner")
    if not isinstance(owner, dict):
        return ""
    for key in ("uniqueId", "unique_id", "uniqueid", "display_id", "displayId"):
        value = owner.get(key)
        if isinstance(value, str) and value:
            return value.lstrip("@").lower()
    return ""


def parse_live_room(page: str, user: str | None = None) -> dict | None:
    """Extrait les infos de LIVE d'une page TikTok.

    Retourne ``{"room_id", "status", "title", "confirmed", "mine"}`` ou
    ``None`` si la page ne contient aucune information de LIVE.

    ``user`` permet d'écarter les salles d'*autres* créateurs (TikTok glisse
    des LIVE recommandés dans la page). Se fier à la mauvaise salle donnait
    des « hors ligne » alors que le créateur était bien en direct.
    """
    wanted = (user or "").lstrip("@").lower()
    if not page:
        return None

    payload = None
    match = _REHYDRATION_RE.search(page)
    if match:
        try:
            payload = json.loads(match.group(1))
        except ValueError:
            payload = None

    candidates: list[tuple[int, dict]] = []
    if payload is not None:
        for node in _iter_dicts(payload):
            room_id = node.get("roomId")
            status = node.get("status")
            if not room_id or status is None:
                continue
            if not str(status).isdigit():
                continue
            owner = _owner_of(node)
            if wanted and owner and owner != wanted:
                continue  # salle d'un autre créateur : on l'ignore
            score = 0
            if wanted and owner == wanted:
                score += 10
            if node.get("streamData"):
                score += 2
            if isinstance(node.get("owner"), dict):
                score += 1
            if node.get("title") is not None:
                score += 1
            candidates.append((score, node))

    if candidates:
        candidates.sort(key=lambda item: item[0], reverse=True)
        best = candidates[0][1]
        owner = _owner_of(best)
        return {
            "room_id": str(best.get("roomId")),
            "status": str(best.get("status")),
            "title": _clean_title(best.get("title")),
            "confirmed": bool(best.get("streamData")),
            "owner": owner,
            "mine": bool(wanted and owner == wanted),
        }

    # Page sans JSON exploitable : on tente une lecture brute, mais le résultat
    # devra être confirmé par l'API avant de notifier.
    room_match = _ROOM_ID_RE.search(page)
    if room_match:
        status_match = _STATUS_RE.search(page)
        return {
            "room_id": room_match.group(1),
            "status": status_match.group(1) if status_match else None,
            "title": None,
            "confirmed": False,
            "owner": "",
            "mine": False,
        }
    return None


class LiveDetector:
    """Interroge TikTok pour savoir si un pseudo est en direct."""

    def __init__(self, config: Config, session=None):
        self.config = config
        self.log = get_logger()
        if session is None:
            session, self.backend = http_layer.build_session(
                http_layer.load_cookies(cookies_path())
            )
        else:
            self.backend = "injecté"
        self.session = session
        self._tikrec_failures = 0
        self._tikrec_blocked_until = 0.0

    # -- requêtes ---------------------------------------------------------

    def _get(self, url: str, timeout=PAGE_TIMEOUT, **kwargs):
        try:
            return self.session.get(url, timeout=timeout, **kwargs)
        except Exception as exc:  # curl_cffi et requests lèvent des types différents
            raise NetworkFailure(f"{type(exc).__name__}: {exc}") from exc

    def _json(self, response):
        try:
            return response.json()
        except Exception as exc:
            raise NetworkFailure(f"réponse illisible: {exc}") from exc

    # -- API webcast (utilisée pour confirmer) ----------------------------

    def alive_by_room_id(self, room_id: str) -> bool:
        """``check_alive`` : réponse minuscule, parfaite pour confirmer."""
        url = (
            f"{WEBCAST_URL}/webcast/room/check_alive/"
            f"?aid=1988&region={self.config.region}&room_ids={room_id}"
            "&user_is_login=true"
        )
        response = self._get(url, timeout=API_TIMEOUT)
        if getattr(response, "status_code", 0) != 200:
            raise NetworkFailure(f"check_alive: HTTP {response.status_code}")
        data = self._json(response)
        rooms = data.get("data")
        if not isinstance(rooms, list) or not rooms:
            return False
        room = rooms[0]
        return bool(isinstance(room, dict) and room.get("alive"))

    def _api_payload(self, user: str) -> dict:
        """Charge utile JSON de l'API web pour un pseudo."""
        params = dict(API_LIVE_PARAMS)
        params["uniqueId"] = user
        response = self._get(
            f"{BASE_URL}/api-live/user/room/",
            params=params,
            timeout=API_TIMEOUT,
            allow_redirects=False,
        )
        code = int(getattr(response, "status_code", 0))
        if code != 200:
            raise NetworkFailure(f"API LIVE: HTTP {code}")

        data = self._json(response)
        if not isinstance(data, dict):
            raise NetworkFailure("API LIVE: réponse inattendue")

        status_code = data.get("statusCode", data.get("status_code"))
        payload = data.get("data")
        if payload is None and status_code not in (0, None):
            # Code inconnu (19881005, 19881007…) : TikTok ne dit pas
            # clairement « pas en direct », donc on ne conclut rien.
            raise NetworkFailure(f"API LIVE: statusCode {status_code}")
        if not isinstance(payload, dict):
            payload = {}
        return payload

    def api_state(self, user: str) -> tuple[str, dict | None]:
        """Avis de l'API web : ``("live"|"offline"|"unknown", salle)``.

        C'est le filet de secours quand la page est bloquée : une seule petite
        requête JSON, et elle passe souvent là où la page est filtrée.
        """
        try:
            payload = self._api_payload(user)
        except Exception as exc:
            self.log.debug(f"@{user}: API LIVE injoignable ({exc!r})")
            return "unknown", None

        if not payload:
            return "unknown", None  # réponse vide : on ne conclut rien

        room = payload.get("liveRoom") or payload.get("live_room")
        if not isinstance(room, dict) or not room:
            # TikTok ne donne pas de salle : « hors ligne » seulement s'il
            # décrit bien le créateur (sinon on ne sait pas).
            user_obj = payload.get("user")
            if isinstance(user_obj, dict):
                if not (user_obj.get("roomId") or user_obj.get("room_id")):
                    return "offline", None
            return "unknown", None

        status = room.get("status")
        if status is not None and str(status) not in ACTIVE_STATUSES:
            return "offline", None

        owner = room.get("owner") if isinstance(room.get("owner"), dict) else {}
        owner_uid = ""
        for key in ("uniqueId", "unique_id"):
            if isinstance(owner.get(key), str):
                owner_uid = owner[key].lstrip("@").lower()
                break
        if owner_uid and owner_uid != user.lstrip("@").lower():
            return "unknown", None  # salle recommandée d'un autre créateur

        room_id = (
            room.get("id_str")
            or room.get("roomId")
            or room.get("room_id")
            or room.get("id")
        )
        if not room_id:
            return "unknown", None
        return "live", {
            "room_id": str(room_id),
            "title": _clean_title(room.get("title")),
            "status": str(status) if status is not None else None,
        }

    def room_for_user(self, user: str) -> dict | None:
        """Salle LIVE actuelle d'un pseudo (``None`` = rien de sûr)."""
        state, room = self.api_state(user)
        return room if state == "live" else None

    def _api_says_live(self, user: str) -> LiveStatus | None:
        """Second avis avant de conclure « hors ligne »."""
        if not self.config.confirm_offline_with_api:
            return None
        try:
            self.pause_between()
            room = self.room_for_user(user)
        except Exception as exc:  # une confirmation ratée ne doit rien casser
            self.log.debug(f"@{user}: confirmation API impossible ({exc!r})")
            return None
        if not room:
            return None
        self.log.info(f"@{user}: la page disait « hors ligne », l'API dit EN DIRECT.")
        return LiveStatus(
            user=user,
            live=True,
            room_id=room.get("room_id"),
            title=room.get("title"),
            method="api",
        )

    def _offline(
        self, user: str, method: str, room_id: str | None = None
    ) -> LiveStatus:
        """Conclut « hors ligne », après confirmation par l'API web."""
        live = self._api_says_live(user)
        if live is not None:
            return live
        return LiveStatus(user=user, live=False, room_id=room_id, method=method)

    # -- méthode 1 : la page du LIVE --------------------------------------

    def _check_from_page(self, user: str) -> LiveStatus:
        url = f"{BASE_URL}/@{user}/live"
        response = self._get(url, allow_redirects=False)
        code = int(getattr(response, "status_code", 0))
        headers = getattr(response, "headers", {}) or {}
        location = headers.get("Location") or headers.get("location") or ""

        if code in (301, 302, 303, 307, 308):
            lowered = location.lower()
            if "login" in lowered or re.search(r"tiktok\.com/live(\?|$)", lowered):
                raise CountryBlocked(
                    "TikTok demande une connexion (pays restreint ou compte privé)."
                )
            return self._offline(user, "page")

        if code in (403, 429):
            raise WafBlocked(
                f"TikTok bloque temporairement les requêtes (HTTP {code})."
            )
        if code != 200:
            raise NetworkFailure(f"HTTP {code} sur la page du LIVE")

        page = getattr(response, "text", "") or ""
        lowered = page.lower()
        if any(marker in lowered for marker in WAF_MARKERS):
            raise WafBlocked("TikTok affiche une page de vérification (WAF).")

        room = parse_live_room(page, user)
        if room is None:
            if len(page) < MIN_PAGE_BYTES:
                raise WafBlocked(
                    f"TikTok renvoie un écran de contrôle ({len(page)} octets) "
                    "au lieu de la fiche du créateur."
                )
            return self._offline(user, "page")

        room_id = room["room_id"]
        status = room["status"]

        # Salle non active : certaine seulement si elle est bien la sienne.
        if status is not None and status not in ACTIVE_STATUSES:
            if room["mine"]:
                return LiveStatus(user=user, live=False, room_id=room_id, method="page")
            return self._offline(user, "page", room_id=room_id)

        # Lecture partielle de la page : on confirme avant de déranger
        # l'utilisateur (une fausse alerte est plus gênante qu'un retard).
        if not room["confirmed"] and self.config.confirm_with_webcast:
            if not self.alive_by_room_id(room_id):
                return LiveStatus(user=user, live=False, room_id=room_id, method="page")

        return LiveStatus(
            user=user,
            live=True,
            room_id=room_id,
            title=room["title"],
            method="page",
        )

    # -- méthode 2 : tikrec + check_alive (secours) -----------------------

    def _tikrec_available(self) -> bool:
        if not self.config.use_tikrec_fallback:
            return False
        return time.monotonic() >= self._tikrec_blocked_until

    def _tikrec_failed(self) -> None:
        self._tikrec_failures += 1
        if self._tikrec_failures >= 2:
            self._tikrec_blocked_until = time.monotonic() + 30 * 60
            self.log.warning(
                "Secours tikrec indisponible : mis de côté pendant 30 minutes."
            )

    def _tikrec_succeeded(self) -> None:
        self._tikrec_failures = 0
        self._tikrec_blocked_until = 0.0

    def _check_from_tikrec(self, user: str) -> LiveStatus | None:
        if not self._tikrec_available():
            return None
        try:
            sign = self._get(
                f"{TIKREC_API}/tiktok/room/api/sign",
                params={"unique_id": user},
                timeout=API_TIMEOUT,
            )
            if getattr(sign, "status_code", 0) != 200:
                raise NetworkFailure(f"tikrec: HTTP {sign.status_code}")
            signed_path = (self._json(sign) or {}).get("signed_path")
            if not signed_path:
                raise NetworkFailure("tikrec: réponse sans signed_path")

            signed_url = (
                BASE_URL + signed_path
                if str(signed_path).startswith("/")
                else urljoin(BASE_URL, str(signed_path))
            )
            page = self._get(signed_url, timeout=PAGE_TIMEOUT)
            if getattr(page, "status_code", 0) != 200:
                raise NetworkFailure(f"page signée: HTTP {page.status_code}")
            data = self._json(page) or {}
            payload = data.get("data") if isinstance(data, dict) else None
            if not isinstance(payload, dict):
                raise NetworkFailure("tikrec: structure inattendue")

            user_data = payload.get("user") or {}
            room_id = user_data.get("roomId")
            self._tikrec_succeeded()

            if not room_id:
                # Le créateur n'est simplement pas en direct.
                return LiveStatus(user=user, live=False, method="tikrec")

            room_id = str(room_id)
            if not self.alive_by_room_id(room_id):
                return LiveStatus(
                    user=user, live=False, room_id=room_id, method="tikrec"
                )
            return LiveStatus(user=user, live=True, room_id=room_id, method="tikrec")

        except DetectorError as exc:
            self._tikrec_failed()
            self.log.debug(f"@{user}: secours tikrec en échec ({exc})")
            return None

    def probe(self, user: str) -> dict:
        """Rassemble les faits bruts sur un pseudo (pour diagnostiquer).

        Sert si TikTok change ses pages : on voit immédiatement ce que le
        serveur renvoie et ce que le programme a su en lire.
        """
        url = f"{BASE_URL}/@{user}/live"
        info: dict = {"pseudo": user, "url": url}
        try:
            response = self.session.get(
                url, timeout=PAGE_TIMEOUT, allow_redirects=False
            )
        except Exception as exc:
            info["erreur"] = f"{type(exc).__name__}: {exc}"
            return info

        code = int(getattr(response, "status_code", 0))
        headers = getattr(response, "headers", {}) or {}
        page = getattr(response, "text", "") or ""
        info["http"] = code
        info["redirection"] = headers.get("Location") or headers.get("location") or ""
        info["taille_page"] = len(page)
        info["page_de_live"] = "__UNIVERSAL_DATA_FOR_REHYDRATION__" in page
        info["page_de_verification"] = any(
            marker in page.lower() for marker in WAF_MARKERS
        )
        info["roomId_dans_le_texte"] = bool(_ROOM_ID_RE.search(page))

        room = parse_live_room(page, user)
        info["salle_lue"] = room
        verdict, api_room = self.api_state(user)
        if verdict == "live" and api_room:
            info["api_live"] = api_room
        elif verdict == "offline":
            info["api_live"] = "aucune salle (hors ligne)"
        else:
            info["api_live"] = "réponse inexploitable (code inconnu ou bloquée)"
        if room:
            try:
                info["check_alive"] = self.alive_by_room_id(room["room_id"])
            except DetectorError as exc:
                info["check_alive"] = f"erreur: {exc}"
        return info

    def pause_between(self, count: int | None = None) -> None:
        """Pause respectueuse entre deux pseudos."""
        time.sleep(self.config.between_requests_delay(count))

    # -- point d'entrée ---------------------------------------------------

    def check(self, user: str) -> LiveStatus:
        """Retourne l'état LIVE d'un pseudo (jamais d'exception)."""
        try:
            return self._check_from_page(user)
        except DetectorError as exc:
            self.log.debug(f"@{user}: méthode page en échec ({exc})")
            page_error = exc
        except Exception as exc:  # garde-fou : rien ne doit arrêter la boucle
            self.log.debug(f"@{user}: erreur inattendue ({exc!r})")
            page_error = NetworkFailure(f"{type(exc).__name__}: {exc}")

        # La page n'a rien donné : l'API web est le filet le plus léger.
        if page_error.kind in ("bloque", "reseau"):
            try:
                self.pause_between()
            except Exception:
                pass
            state, room = self.api_state(user)
            if state == "live":
                self.log.info(f"@{user}: page filtrée, l'API dit EN DIRECT.")
                return LiveStatus(
                    user=user,
                    live=True,
                    room_id=room.get("room_id") if room else None,
                    title=room.get("title") if room else None,
                    method="api",
                )
            if state == "offline":
                return LiveStatus(user=user, live=False, method="api")

        fallback = self._check_from_tikrec(user)
        if fallback is not None:
            return fallback

        return LiveStatus(
            user=user,
            live=False,
            error=str(page_error),
            kind=page_error.kind,
        )
