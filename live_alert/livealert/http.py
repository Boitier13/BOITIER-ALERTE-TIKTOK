"""Petite couche HTTP : curl_cffi si présent, sinon requests.

TikTok filtre les clients qui ne ressemblent pas à un navigateur. curl_cffi
imite l'empreinte TLS de Chrome ; s'il n'est pas installé, on retombe
proprement sur requests (moins fiable, mais l'application démarre quand même).
"""

from __future__ import annotations

import json
from pathlib import Path

import requests

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0.6478.127 Safari/537.36"
    ),
    "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
    "Accept": (
        "text/html,application/xhtml+xml,application/xml;q=0.9,"
        "image/avif,image/webp,*/*;q=0.8"
    ),
    "Referer": "https://www.tiktok.com/",
    "Origin": "https://www.tiktok.com",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Dest": "document",
    "Upgrade-Insecure-Requests": "1",
}

BACKEND_CURL = "curl_cffi"
BACKEND_REQUESTS = "requests"


def load_cookies(path: Path) -> dict:
    """Lit cookies.json s'il existe (facultatif, aide dans certains pays)."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(k): str(v) for k, v in data.items() if v}


def build_session(cookies: dict | None = None):
    """Retourne (session, nom_du_backend)."""
    cookies = cookies or {}
    try:
        from curl_cffi import Session

        session = Session(impersonate="chrome136", http_version="v1")
        backend = BACKEND_CURL
    except Exception:  # pas installé, ou version incompatible
        session = requests.Session()
        backend = BACKEND_REQUESTS

    try:
        session.headers.update(BROWSER_HEADERS)
        if cookies:
            session.cookies.update(cookies)
    except Exception:
        pass

    return session, backend


def close_session(session) -> None:
    close = getattr(session, "close", None)
    if close:
        try:
            close()
        except Exception:
            pass
