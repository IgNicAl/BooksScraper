"""Tests for src/logging_mode.py."""

import logging

from src.logging_mode import is_logs_mode, log_routine, set_logs_mode


def test_log_routine_uses_debug_by_default(caplog):
    set_logs_mode(False)
    logger = logging.getLogger("test.logging_mode")
    with caplog.at_level(logging.DEBUG, logger="test.logging_mode"):
        log_routine(logger, "routine %s", "msg")
    assert "routine msg" in caplog.text

    caplog.clear()
    with caplog.at_level(logging.INFO, logger="test.logging_mode"):
        log_routine(logger, "hidden %s", "x")
    assert "hidden" not in caplog.text


def test_log_routine_uses_info_in_logs_mode(caplog):
    set_logs_mode(True)
    try:
        logger = logging.getLogger("test.logging_mode.logs")
        with caplog.at_level(logging.INFO, logger="test.logging_mode.logs"):
            log_routine(logger, "visible %s", "ok")
        assert "visible ok" in caplog.text
        assert is_logs_mode() is True
    finally:
        set_logs_mode(False)
    assert is_logs_mode() is False
