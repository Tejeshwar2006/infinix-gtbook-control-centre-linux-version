"""Logging configuration. File logging always on, console only in --debug."""
from __future__ import annotations

import logging
import logging.handlers

from app.config import LOG_FILE, ensure_dirs

_CONFIGURED = False


def setup_logging(debug: bool = False) -> logging.Logger:
    global _CONFIGURED
    logger = logging.getLogger("gtctl")
    if _CONFIGURED:
        return logger

    logger.setLevel(logging.DEBUG if debug else logging.INFO)

    try:
        ensure_dirs()
        file_handler = logging.handlers.RotatingFileHandler(
            LOG_FILE, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
        )
        file_handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s")
        )
        logger.addHandler(file_handler)
    except (OSError, PermissionError):
        pass  # file logging is best-effort

    if debug:
        console = logging.StreamHandler()
        console.setFormatter(logging.Formatter("%(levelname)-7s %(name)s: %(message)s"))
        logger.addHandler(console)

    _CONFIGURED = True
    return logger
