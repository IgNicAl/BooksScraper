"""Toggle between compact UI (default) and line-by-line logging (--logs)."""

from __future__ import annotations

import logging

_logs_mode = False


def set_logs_mode(enabled: bool) -> None:
    global _logs_mode
    _logs_mode = enabled


def is_logs_mode() -> bool:
    return _logs_mode


def log_routine(logger: logging.Logger, msg: str, *args: object) -> None:
    if _logs_mode:
        logger.info(msg, *args)
    else:
        logger.debug(msg, *args)
