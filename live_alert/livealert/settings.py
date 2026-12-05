"""Réglages (config.json) et liste des pseudos (channels.txt)."""

from __future__ import annotations

import json
import random
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

APP_NAME = "LiveAlert"
APP_TITLE = "LiveAlert TikTok"

# Toutes les valeurs modifiables sont aussi écrites dans config.json pour que
# l'utilisateur puisse les voir et les changer sans lire le code.
CONFIG_VERSION = 2

DEFAULT_CONFIG: dict = {
    "check_interval_seconds": 180,
    "config_version": 2,
    "max_channels": 80,
    "region": "CH",
    "confirm_with_webcast": True,
    "confirm_offline_with_api": True,
    "use_tikrec_fallback": True,
    "open_live_on_click": True,
    "notification_sound": True,
    "notify_on_start_if_live": True,
    "alert_cooldown_hours": 6,
    "request_delay_seconds": 0.9,
    "request_delay_jitter_seconds": 0.8,
    "waf_max_backoff_seconds": 1800,
}

DEFAULTS_TEXT = {
    "check_interval_seconds": "Temps entre deux tours de surveillance, en secondes.",
    "max_channels": "Nombre maximum de pseudos surveillés.",
    "region": "Région envoyée à TikTok (CH = valeur utilisée par le projet d'origine).",
    "confirm_with_webcast": "Vérifie une 2e fois quand la page est ambiguë.",
    "use_tikrec_fallback": "Utilise le service gratuit tikrec.com en secours.",
    "open_live_on_click": "Clic sur la notification = ouvre le LIVE dans le navigateur.",
    "notification_sound": "Joue le son Windows avec la notification.",
    "notify_on_start_if_live": "Prévient au démarrage si quelqu'un est déjà en live.",
    "alert_cooldown_hours": "Délai avant de re-signaler le même live (heures).",
    "request_delay_seconds": "Pause minimum entre deux pseudos (secondes).",
    "request_delay_jitter_seconds": "Hasard ajouté à cette pause (secondes).",
    "waf_max_backoff_seconds": "Attente maximum quand TikTok bloque temporairement.",
}

# Un pseudo TikTok : 2 à 24 caractères, lettres/chiffres/underscore/point.
_TOKEN = r"[A-Za-z0-9_.]{2,24}"
_URL_USER_RE = re.compile(
    r"(?:vm\.|vt\.)?tiktok\.com/(@?)(" + _TOKEN + r")", re.IGNORECASE
)
_AT_USER_RE = re.compile(r"@(" + _TOKEN + r")")
_BARE_RE = re.compile(r"^" + _TOKEN + r"$")
_SHORT_LINK_RE = re.compile(r"(?:vm|vt)\.tiktok\.com/", re.IGNORECASE)

# Mots qui ne sont pas des pseudos quand on colle une adresse TikTok.
_RESERVED = {
    "live",
    "video",
    "videos",
    "foryou",
    "following",
    "followers",
    "explore",
    "upload",
    "search",
    "tag",
    "discover",
    "trending",
    "music",
    "sound",
    "tiktok",
    "share",
    "embed",
    "api",
}


def plural(count: int, singular: str, plural_form: str | None = None) -> str:
    """« 1 pseudo » / « 12 pseudos » : un détail qui évite les textes bizarres."""
    word = singular if count == 1 else (plural_form or singular + "s")
    return f"{count} {word}"


def agree(count: int, singular: str, plural_form: str) -> str:
    """« 1 reconnu » / « 3 reconnus »."""
    return singular if count <= 1 else plural_form


def app_dir() -> Path:
    """Dossier de l'application (à côté de LiveAlert.pyw)."""
    if getattr(sys, "frozen", False):  # exécutable PyInstaller
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


def config_path() -> Path:
    return app_dir() / "config.json"


def channels_path() -> Path:
    return app_dir() / "channels.txt"


def state_path() -> Path:
    return app_dir() / "state.json"


def log_path() -> Path:
    return app_dir() / "livealert.log"


def cookies_path() -> Path:
    return app_dir() / "cookies.json"


def icon_ico_path() -> Path:
    """Icône des raccourcis et de la zone de notification."""
    return app_dir() / "livealert.ico"


def icon_png_path() -> Path:
    """Image des toasts Windows (un .ico n'y est pas accepté)."""
    return app_dir() / "livealert.png"


@dataclass
class Config:
    """Réglages de l'application, avec des valeurs par défaut sûres."""

    check_interval_seconds: int = 180
    config_version: int = 2
    max_channels: int = 80
    region: str = "CH"
    confirm_with_webcast: bool = True
    confirm_offline_with_api: bool = True
    use_tikrec_fallback: bool = True
    open_live_on_click: bool = True
    notification_sound: bool = True
    notify_on_start_if_live: bool = True
    alert_cooldown_hours: int = 6
    request_delay_seconds: float = 0.9
    request_delay_jitter_seconds: float = 0.8
    waf_max_backoff_seconds: int = 1800

    def min_interval_seconds(self, channel_count: int) -> int:
        """Intervalle minimal raisonnable pour ne pas marteler TikTok."""
        per_channel = (
            self.request_delay_seconds + self.request_delay_jitter_seconds / 2 + 0.7
        )
        return int(channel_count * per_channel + 25)

    def effective_interval(self, channel_count: int) -> int:
        """Intervalle réellement utilisé (jamais moins que le minimum)."""
        return max(
            int(self.check_interval_seconds), self.min_interval_seconds(channel_count)
        )

    def between_requests_delay(self, channel_count: int | None = None) -> float:
        """Pause à respecter entre deux pseudos (secondes).

        Plus la liste est longue, plus on étale les requêtes : c'est ce qui
        évite de déclencher la protection de TikTok (réponses vides, pages
        de contrôle) au bout de quelques noms.
        """
        base = float(self.request_delay_seconds)
        if channel_count and channel_count > 20:
            base = max(base, min(3.0, base + (channel_count - 20) * 0.05))
        return base + random.uniform(0, self.request_delay_jitter_seconds)

    def to_dict(self) -> dict:
        return {key: getattr(self, key) for key in DEFAULT_CONFIG}


def _coerce(value, template):
    """Force le type de la valeur par défaut (un JSON édité à la main peut être faux)."""
    try:
        if isinstance(template, bool):
            if isinstance(value, str):
                return value.strip().lower() in {"1", "true", "yes", "oui", "on"}
            return bool(value)
        if isinstance(template, int):
            return max(1, int(float(value)))
        if isinstance(template, float):
            return max(0.0, float(value))
        if isinstance(template, str):
            return str(value)
    except (TypeError, ValueError):
        return template
    return value


def load_config(path: Path | None = None) -> Config:
    """Lit config.json ; le crée ou le complète si nécessaire."""
    path = path or config_path()
    raw: dict = {}

    if path.exists():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                raw = loaded
        except (OSError, ValueError):
            raw = {}

    values = {}
    for key, default in DEFAULT_CONFIG.items():
        values[key] = _coerce(raw.get(key, default), default)

    # Migration 1.3.0 : le plafond était de 50 et n'était pas réglable dans
    # l'interface. On l'élève à 80 une seule fois ; ensuite, le choix de
    # l'utilisateur (fenêtre « Réglages ») est respecté.
    stored_version = raw.get("config_version")
    if not isinstance(stored_version, int) or stored_version < CONFIG_VERSION:
        # On ne touche pas à une valeur choisie exprès (ex. 10 pour tester) :
        # on n'élève que l'ancienne valeur par défaut, restée intacte.
        if raw.get("max_channels") in (None, 50):
            values["max_channels"] = DEFAULT_CONFIG["max_channels"]
        values["config_version"] = CONFIG_VERSION

    config = Config(**values)

    # (Ré)écrit le fichier : l'utilisateur voit tous les réglages et les
    # nouvelles options apparaissent après une mise à jour.
    if raw != config.to_dict():
        try:
            save_config(config, path)
        except OSError:
            pass

    return config


def save_config(config: Config, path: Path | None = None) -> None:
    path = path or config_path()
    payload = config.to_dict()
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    path.write_text(text, encoding="utf-8")


@dataclass
class ChannelList:
    """Pseudos retenus + lignes ignorées (pour prévenir l'utilisateur)."""

    channels: list[str] = field(default_factory=list)
    ignored: list[str] = field(default_factory=list)
    truncated: int = 0


def normalize_channels(text: str, max_channels: int = 80) -> ChannelList:
    """Transforme un texte libre en liste de pseudos propres.

    Accepte ``@pseudo``, ``pseudo``, ``https://www.tiktok.com/@pseudo``,
    ``.../@pseudo/live`` ou n'importe quel texte collé depuis TikTok.
    """
    result = ChannelList()
    seen: set[str] = set()

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        found: list[str] = []
        if _SHORT_LINK_RE.search(line):
            result.ignored.append(line)
            continue

        for match in _URL_USER_RE.finditer(line):
            name = match.group(2)
            # "tiktok.com/live" -> mot réservé ; "tiktok.com/@tiktok" -> vrai pseudo.
            if not match.group(1) and name.lower() in _RESERVED:
                continue
            found.append(name)
        # Une ligne peut mélanger une adresse et des @pseudos : on prend tout.
        for match in _AT_USER_RE.finditer(line):
            found.append(match.group(1))
        if not found and _BARE_RE.match(line):
            if line.lower() in _RESERVED:
                continue
            found.append(line)

        if not found:
            result.ignored.append(line)
            continue

        for name in found:
            key = name.lower()
            if key in seen:
                continue
            if len(result.channels) >= max_channels:
                result.truncated += 1
                continue
            seen.add(key)
            result.channels.append(name)

    return result


def load_channels(max_channels: int = 80, path: Path | None = None) -> ChannelList:
    path = path or channels_path()
    if not path.exists():
        return ChannelList()
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return ChannelList()
    return normalize_channels(text, max_channels)


# Clés dont la valeur est une liste de comptes que l'on suit (prioritaires).
_FOLLOWING_KEYS = {
    "following",
    "followings",
    "followinglist",
    "following_list",
    "abonnements",
}

# Clés dont la valeur est une liste d'abonnés (eux ne nous intéressent pas :
# ce sont des gens qui nous suivent, pas des créateurs à surveiller).
_FOLLOWER_KEYS = {
    "follower",
    "followers",
    "followerlist",
    "follower_list",
    "abonnes",
    "abonnés",
}

# Clés que TikTok utilise (export de données, API) pour le pseudo.
_HANDLE_KEYS = {
    "username",
    "user_name",
    "usernames",
    "uniqueid",
    "unique_id",
    "uniqueidstr",
    "handle",
}


def _collect_handles(node, following: list, others: list, depth: int = 0) -> None:
    """Parcourt un JSON et classe les pseudos trouvés.

    ``following`` reçoit les comptes suivis (ce que l'on veut), ``others``
    tout le reste (profil, abonnés...). Si l'export contient une liste
    d'abonnements, elle sera donc préférée au reste.
    """
    if depth > 25:
        return
    if isinstance(node, dict):
        for key, value in node.items():
            low_key = str(key).lower()
            if isinstance(value, str) and low_key in _HANDLE_KEYS:
                others.append(value)
            elif isinstance(value, list) and low_key in _FOLLOWING_KEYS:
                _collect_list(value, following, depth)
            elif isinstance(value, list) and low_key in _FOLLOWER_KEYS:
                continue  # abonnés : inutiles pour la surveillance
            else:
                _collect_handles(value, following, others, depth + 1)
    elif isinstance(node, list):
        for value in node:
            _collect_handles(value, following, others, depth + 1)


def _collect_list(items, target: list, depth: int) -> None:
    """Liste d'abonnements : chaînes directes ou objets imbriqués."""
    for item in items:
        if isinstance(item, str):
            target.append(item)
        else:
            # Tout ce qui est trouvé ici appartient aux abonnements.
            _collect_handles(item, target, target, depth + 1)


def _listing_from_names(names, max_channels: int) -> ChannelList:
    listing = ChannelList()
    seen: set[str] = set()
    for name in names:
        clean = str(name).strip().lstrip("@").strip()
        if not _BARE_RE.match(clean):
            continue
        key = clean.lower()
        if key in seen:
            continue
        if len(listing.channels) >= max_channels:
            listing.truncated += 1
            continue
        seen.add(key)
        listing.channels.append(clean)
    return listing


def extract_usernames(text: str, max_channels: int = 80) -> ChannelList:
    """Extrait des pseudos d'un texte libre **ou** d'un export JSON de TikTok.

    Utilisé par ``--import`` : on peut lui donner la page des abonnements
    copiée depuis le navigateur, un fichier texte, ou le JSON de l'export
    de données TikTok.
    """
    stripped = text.lstrip()
    if stripped[:1] in ("{", "["):
        try:
            data = json.loads(stripped)
        except ValueError:
            data = None
        if data is not None:
            following: list = []
            others: list = []
            _collect_handles(data, following, others)
            # La liste d'abonnements prime : elle seule décrit les créateurs.
            return _listing_from_names(following or others, max_channels)
    return normalize_channels(text, max_channels)


def save_channel_names(names, path: Path | None = None) -> None:
    """Réécrit la liste des pseudos en conservant les commentaires d'en-tête.

    Utilisé par la fenêtre de gestion : elle ne manipule que des noms, le
    fichier reste lisible et les explications du modèle sont préservées.
    """
    path = path or channels_path()
    comments = []
    if path.exists():
        try:
            for line in path.read_text(
                encoding="utf-8-sig", errors="replace"
            ).splitlines():
                if line.strip().startswith("#"):
                    comments.append(line)
        except OSError:
            comments = []

    lines = []
    if comments:
        lines.extend(comments)
        lines.append("")
    lines.extend(f"@{name.lstrip('@').strip()}" for name in names)
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


CHANNELS_TEMPLATE = """\
# ---------------------------------------------------------------------------
#  LiveAlert TikTok — liste des pseudos à surveiller
# ---------------------------------------------------------------------------
#  1. Remplace les lignes d'exemple ci-dessous par tes propres pseudos.
#  2. Un pseudo par ligne. Les trois écritures fonctionnent :
#
#        charlidamelio
#        @charlidamelio
#        https://www.tiktok.com/@charlidamelio
#
#  3. Les lignes qui commencent par # sont ignorées (ce sont des commentaires).
#  4. Maximum 80 pseudos.
#  5. Enregistre le fichier : LiveAlert le relit tout seul au tour suivant.
#     (Menu de l'icône -> "Vérifier maintenant" pour ne pas attendre.)
#
#  Supprime les 3 lignes d'exemple ci-dessous avant d'ajouter les tiennes.
# ---------------------------------------------------------------------------

# @exemple_a_supprimer
# @deuxieme_exemple
# https://www.tiktok.com/@troisieme_exemple/live
"""
