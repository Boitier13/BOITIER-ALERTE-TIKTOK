"""Journalisation : un fichier qui tourne, et la console si elle existe."""

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOGGER_NAME = "livealert"


def get_logger() -> logging.Logger:
    """Retourne le journal de l'application (sans rien configurer)."""
    return logging.getLogger(LOGGER_NAME)


def setup_logging(log_path: Path, console: bool = False) -> logging.Logger:
    """Configure le journal. Idempotent : un seul fichier par processus."""
    logger = get_logger()
    logger.setLevel(logging.DEBUG)
    logger.propagate = False

    if not any(isinstance(h, RotatingFileHandler) for h in logger.handlers):
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            log_path,
            maxBytes=1024 * 1024,
            backupCount=2,
            encoding="utf-8",
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
        )
        logger.addHandler(file_handler)

    # Sous pythonw.exe (fenêtre masquée) sys.stderr vaut None : pas de console.
    has_console = console and sys.stderr is not None
    if has_console and not any(
        isinstance(h, logging.StreamHandler) and not isinstance(h, RotatingFileHandler)
        for h in logger.handlers
    ):
        stream = logging.StreamHandler()
        stream.setLevel(logging.INFO)
        stream.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(stream)

    return logger
