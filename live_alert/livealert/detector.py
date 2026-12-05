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
_ENDED_MARKERS = (
    "live est terminé",
    "live has ended",
    "this live has ended",
    "live is over",
)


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


def parse_live_room(page: str) -> dict | None:
    """Extrait les infos de LIVE d'une page TikTok.

    Retourne ``{"room_id", "status", "title", "confirmed"}`` ou ``None`` si la
    page ne contient aucune information de LIVE.
    """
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
            score = 0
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
        return {
            "room_id": str(best.get("roomId")),
            "status": str(best.get("status")),
            "title": _clean_title(best.get("title")),
            "confirmed": bool(best.get("streamData")),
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
            return LiveStatus(user=user, live=False, method="page")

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
        if any(marker in lowered for marker in _ENDED_MARKERS):
            return LiveStatus(user=user, live=False, method="page")

        room = parse_live_room(page)
        if room is None:
            return LiveStatus(user=user, live=False, method="page")

        room_id = room["room_id"]
        status = room["status"]

        # Un statut de salle explicite et non actif (rediffusion, salon fermé)
        # suffit à conclure : inutile de déranger l'API.
        if status is not None and status not in ACTIVE_STATUSES:
            return LiveStatus(user=user, live=False, room_id=room_id, method="page")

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

        room = parse_live_room(page)
        info["salle_lue"] = room
        if room:
            try:
                info["check_alive"] = self.alive_by_room_id(room["room_id"])
            except DetectorError as exc:
                info["check_alive"] = f"erreur: {exc}"
        return info

    def pause_between(self) -> None:
        """Pause respectueuse entre deux pseudos."""
        time.sleep(self.config.between_requests_delay())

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

        fallback = self._check_from_tikrec(user)
        if fallback is not None:
            return fallback

        return LiveStatus(
            user=user,
            live=False,
            error=str(page_error),
            kind=page_error.kind,
        )
