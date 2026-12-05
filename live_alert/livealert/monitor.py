"""Boucle de surveillance : relit la liste, vérifie, alerte une seule fois."""

from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass, field

from livealert.detector import LiveDetector, LiveStatus
from livealert.logbook import get_logger
from livealert.settings import (
    ChannelList,
    Config,
    channels_path,
    load_channels,
    plural,
    state_path,
)

PAUSE_STEP_SECONDS = 5
MAX_BACKOFF_LEVEL = 5
# Un blocage de TikTok ne doit pas arrêter tout le tour : on saute le pseudo
# concerné (il repassera au tour suivant) et on continue. Au-delà de ce
# nombre de blocages d'affilée, inutile d'insister.
MAX_BLOCKS_PER_CYCLE = 4
BLOCK_PAUSE_SECONDS = 15.0


@dataclass
class ChannelState:
    """Ce que l'on sait d'un pseudo (conservé entre deux démarrages)."""

    live: bool = False
    room_id: str | None = None
    title: str | None = None
    since: float | None = None
    alerted_at: float | None = None
    checked_at: float | None = None
    errors: int = 0
    last_error: str = ""

    def to_dict(self) -> dict:
        return {
            "live": self.live,
            "room_id": self.room_id,
            "title": self.title,
            "since": self.since,
            "alerted_at": self.alerted_at,
            "checked_at": self.checked_at,
        }

    @classmethod
    def from_dict(cls, data) -> ChannelState:
        if not isinstance(data, dict):
            return cls()
        return cls(
            live=bool(data.get("live")),
            room_id=data.get("room_id"),
            title=data.get("title"),
            since=data.get("since"),
            alerted_at=data.get("alerted_at"),
            checked_at=data.get("checked_at"),
        )


@dataclass
class CycleSummary:
    checked: int = 0
    live: list[str] = field(default_factory=list)
    errors: int = 0
    blocked: bool = False
    started_at: float = 0.0
    duration: float = 0.0
    total: int = 0


class Monitor:
    """Surveille une liste de pseudos en tâche de fond."""

    def __init__(
        self,
        config: Config,
        detector: LiveDetector,
        on_live=None,
        on_cycle=None,
        state_file=None,
        channels_file=None,
        sleeper=time.sleep,
    ):
        self.config = config
        self.detector = detector
        self.on_live = on_live
        self.on_cycle = on_cycle
        self.state_file = state_file or state_path()
        self.channels_file = channels_file or channels_path()
        self.sleeper = sleeper
        self.log = get_logger()

        self.states: dict[str, ChannelState] = {}
        self.channels: list[str] = []
        self.ignored: list[str] = []
        self.truncated = 0
        self.last_summary = CycleSummary()
        self.last_cycle_at: float | None = None
        self.next_cycle_at: float | None = None
        self.backoff_until = 0.0
        self.running = False

        self._backoff_level = 0
        self._first_cycle = True
        # Rotation d'un tour à l'autre : si un tour est écourté par un blocage,
        # le suivant commence par les pseudos jamais atteints.
        self._rotation = 0
        self.in_cycle = False
        self.cycle_index = 0
        self.cycle_total = 0
        self._lock = threading.RLock()
        self._channels_signature: tuple | None = None
        self._paused = False
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._thread: threading.Thread | None = None

        self.load_state()

    # -- état sur disque --------------------------------------------------

    def load_state(self) -> None:
        try:
            data = json.loads(self.state_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        channels = data.get("channels") if isinstance(data, dict) else None
        if isinstance(channels, dict):
            self.states = {
                str(user): ChannelState.from_dict(value)
                for user, value in channels.items()
            }

    def save_state(self) -> None:
        payload = {
            "version": 1,
            "saved_at": time.time(),
            "channels": {user: state.to_dict() for user, state in self.states.items()},
        }
        try:
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            self.state_file.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except OSError as exc:
            self.log.debug(f"Impossible d'écrire state.json: {exc}")

    def reset_state(self) -> None:
        self.states = {}
        self.save_state()

    # -- liste des pseudos ------------------------------------------------

    def reload_channels(self, force: bool = False) -> ChannelList:
        """Relit channels.txt ; l'utilisateur n'a pas besoin de redémarrer."""
        try:
            stat = self.channels_file.stat()
            signature = (stat.st_mtime_ns, stat.st_size)
        except OSError:
            signature = None

        if signature == self._channels_signature and not force:
            return ChannelList(self.channels, self.ignored, self.truncated)

        listing = load_channels(self.config.max_channels, self.channels_file)
        previous = set(self.channels)
        self.channels = listing.channels
        self.ignored = listing.ignored
        self.truncated = listing.truncated
        self._channels_signature = signature

        added = [user for user in self.channels if user not in previous]
        removed = [user for user in previous if user not in self.channels]
        if added or removed:
            self.log.info(
                f"Liste mise à jour : {len(self.channels)} pseudo(s) "
                f"(+{len(added)} / -{len(removed)})"
            )
        if self.truncated:
            self.log.warning(
                f"Liste trop longue : {self.truncated} pseudo(s) ignoré(s) "
                f"(maximum {self.config.max_channels})."
            )
        if self.ignored:
            self.log.warning(
                f"{len(self.ignored)} ligne(s) illisible(s) dans channels.txt "
                f"(ex. : {self.ignored[0][:60]})"
            )
        return listing

    # -- vérifications ----------------------------------------------------

    def _safe_check(self, user: str) -> LiveStatus:
        try:
            return self.detector.check(user)
        except Exception as exc:  # le détecteur ne doit jamais arrêter la boucle
            self.log.debug(f"@{user}: erreur inattendue ({exc!r})")
            return LiveStatus(
                user=user,
                live=False,
                error=f"{type(exc).__name__}: {exc}",
                kind="erreur",
            )

    def _pause_between(self, count: int | None = None) -> None:
        if self._stop.is_set():
            return
        self.sleeper(self.config.between_requests_delay(count))

    def _enter_backoff(self) -> None:
        self._backoff_level = min(self._backoff_level + 1, MAX_BACKOFF_LEVEL)
        delay = min(
            self.config.waf_max_backoff_seconds, 60 * (2 ** (self._backoff_level - 1))
        )
        self.backoff_until = time.time() + delay
        self.log.warning(
            f"TikTok limite les requêtes : pause de {delay // 60} min "
            "(le programme reprend tout seul)."
        )

    def _register_success(self) -> None:
        self._backoff_level = 0
        self.backoff_until = 0.0

    def _should_alert(self, state: ChannelState, same_live: bool, first: bool) -> bool:
        """Faut-il prévenir l'utilisateur ?

        - nouveau LIVE : oui, toujours ;
        - au démarrage, si le LIVE était déjà en cours : oui une fois, pour ne
          pas laisser croire que la surveillance ne fonctionne pas
          (sauf si on l'a déjà signalé il y a moins de X heures).
        """
        if not same_live:
            return True
        if not (first and self.config.notify_on_start_if_live):
            return False
        if state.alerted_at is None:
            return True
        elapsed = time.time() - state.alerted_at
        return elapsed >= self.config.alert_cooldown_hours * 3600

    def apply(self, status: LiveStatus, first_cycle: bool = False) -> None:
        """Met à jour l'état d'un pseudo et déclenche l'alerte si besoin."""
        state = self.states.get(status.user) or ChannelState()

        if not status.ok:
            state.errors += 1
            state.last_error = f"{status.kind}: {status.error}"
            self.states[status.user] = state
            self.log.debug(f"@{status.user}: {state.last_error}")
            return

        state.errors = 0
        state.last_error = ""
        state.checked_at = time.time()

        if status.live:
            # Même LIVE que la dernière fois ? On ne renotifie pas.
            same_live = state.live and (
                status.room_id is None
                or state.room_id is None
                or state.room_id == status.room_id
            )
            if not same_live:
                state.since = time.time()
                self.log.info(
                    f"@{status.user} est en LIVE (salle {status.room_id}, "
                    f"méthode {status.method})."
                )
            state.live = True
            state.room_id = status.room_id
            state.title = status.title

            alert = self._should_alert(state, same_live, first_cycle)
            if alert:
                state.alerted_at = time.time()
            self.states[status.user] = state

            if alert and self.on_live:
                try:
                    self.on_live(status)
                except Exception as exc:
                    self.log.error(f"Notification impossible : {exc!r}")
            return

        if state.live:
            self.log.info(f"@{status.user} n'est plus en LIVE.")
        state.live = False
        state.room_id = None
        state.title = None
        state.since = None
        self.states[status.user] = state

    def check_all_once(self, progress=None) -> CycleSummary:
        """Un tour complet de surveillance (bloquant)."""
        self.reload_channels()
        users = list(self.channels)
        if users and self._rotation:
            offset = self._rotation % len(users)
            users = users[offset:] + users[:offset]
        summary = CycleSummary(total=len(users), started_at=time.time())
        first_cycle = self._first_cycle
        self.cycle_total = len(users)
        self.cycle_index = 0
        self.in_cycle = True

        if not users:
            self.log.warning(
                "Aucun pseudo à surveiller : ajoute des noms dans channels.txt."
            )
            self.in_cycle = False
            self.last_cycle_at = time.time()
            self.last_summary = summary
            self._first_cycle = False
            return summary

        blocks = 0

        for index, user in enumerate(users):
            if self._stop.is_set() or self._paused:
                break

            self.cycle_index = index + 1
            status = self._safe_check(user)
            self.apply(status, first_cycle=first_cycle)
            summary.checked += 1
            if status.ok and status.live:
                summary.live.append(user)
            elif not status.ok:
                summary.errors += 1
            if status.kind == "bloque":
                summary.blocked = True
                blocks += 1
                if blocks >= MAX_BLOCKS_PER_CYCLE:
                    self.log.warning(
                        f"TikTok bloque {blocks} contrôles d'affilée : "
                        "tour écourté, les pseudos suivants passeront au tour d'après."
                    )
                    break
                # On souffle un peu, puis on continue avec le pseudo suivant.
                self.sleeper(BLOCK_PAUSE_SECONDS)
            elif status.ok:
                self._register_success()

            if progress:
                try:
                    progress(index + 1, len(users), user, status)
                except Exception:
                    pass

            if index < len(users) - 1:
                self._pause_between(len(users))

        if blocks >= MAX_BLOCKS_PER_CYCLE:
            # Trop de refus d'affilée : on laisse TikTok tranquille un moment.
            self._enter_backoff()

        if users:
            self._rotation = (self._rotation + summary.checked) % len(users)

        summary.duration = time.time() - summary.started_at
        self.in_cycle = False
        self.cycle_index = summary.checked
        self._first_cycle = False
        self.last_cycle_at = time.time()
        self.last_summary = summary
        self.save_state()

        self.log.info(
            f"Tour terminé en {summary.duration:.0f} s — "
            f"{len(summary.live)} en LIVE, {summary.errors} erreur(s)."
        )
        if self.on_cycle:
            try:
                self.on_cycle(summary)
            except Exception as exc:
                self.log.error(f"Rappel de fin de tour en échec : {exc!r}")
        return summary

    # -- boucle de fond ---------------------------------------------------

    def _loop(self) -> None:
        self.running = True
        while not self._stop.is_set():
            if self._paused:
                self.next_cycle_at = None
                self._wait(PAUSE_STEP_SECONDS)
                continue

            now = time.time()
            if self.backoff_until > now:
                self.next_cycle_at = self.backoff_until
                self._wait(min(30, self.backoff_until - now))
                continue

            try:
                self.check_all_once()
            except Exception as exc:
                self.in_cycle = False  # l'écran ne reste pas bloqué sur « en cours »
                self.log.error(f"Tour de surveillance interrompu : {exc!r}")

            interval = self.config.effective_interval(max(1, len(self.channels)))
            self.next_cycle_at = time.time() + interval
            self._wait(interval)
        self.running = False

    def _wait(self, seconds: float) -> None:
        self._wake.wait(max(0.1, seconds))
        self._wake.clear()

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._loop, name="livealert", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        if self._thread:
            self._thread.join(timeout=10)
        self.save_state()

    def check_now(self) -> None:
        """Réveille la boucle pour un contrôle immédiat."""
        self.next_cycle_at = time.time()
        self._wake.set()

    def pause(self) -> None:
        self._paused = True
        self.log.info("Surveillance en pause.")
        self._wake.set()

    def resume(self) -> None:
        self._paused = False
        self.log.info("Surveillance reprise.")
        self.check_now()

    def toggle_pause(self) -> bool:
        if self._paused:
            self.resume()
        else:
            self.pause()
        return self._paused

    @property
    def is_paused(self) -> bool:
        return self._paused

    # -- lectures pour l'interface ---------------------------------------

    def snapshot(self) -> list[dict]:
        """Copie de l'état de chaque pseudo (lue par la fenêtre de gestion)."""
        with self._lock:
            rows = []
            for user in self.channels:
                state = self.states.get(user) or ChannelState()
                rows.append(
                    {
                        "user": user,
                        "live": state.live,
                        "room_id": state.room_id,
                        "title": state.title,
                        "errors": state.errors,
                        "since": state.since,
                        "last_error": state.last_error,
                        "alerted_at": state.alerted_at,
                        "checked_at": state.checked_at,
                    }
                )
            return rows

    def live_users(self) -> list[tuple[str, str | None, str | None]]:
        live = [
            (user, state.room_id, state.title)
            for user, state in self.states.items()
            if state.live and user in self.channels
        ]
        live.sort(key=lambda item: self.states[item[0]].since or 0, reverse=True)
        return live

    def error_users(self) -> list[str]:
        return [
            user
            for user in self.channels
            if (self.states.get(user) or ChannelState()).errors > 0
        ]

    def status_line(self) -> str:
        live = self.live_users()
        if self._paused:
            return f"En pause — {len(live)} en LIVE"
        if live:
            names = ", ".join(f"@{user}" for user, _, _ in live[:3])
            if len(live) > 3:
                names += f" +{len(live) - 3}"
            return f"{len(live)} en LIVE : {names}"
        return f"{plural(len(self.channels), 'pseudo')} — personne en LIVE"

    def next_check_in(self) -> int | None:
        if self._paused or self.in_cycle or not self.next_cycle_at:
            return None
        return max(0, int(self.next_cycle_at - time.time()))

    def progress_line(self) -> str | None:
        """Phrase d'avancement pendant un tour (« 12/54 vérifiés »)."""
        if not self.in_cycle:
            return None
        total = self.cycle_total or len(self.channels)
        done = min(self.cycle_index, total) if total else self.cycle_index
        if not total:
            return "vérification en cours…"
        return f"vérification en cours : {max(1, done)} sur {total}"
