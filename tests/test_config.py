"""Smoke tests for src/config.py — constants exist and have the right types."""

import src.config as cfg


def test_urls_are_strings():
    assert isinstance(cfg.BASE_URL, str)
    assert isinstance(cfg.CATALOGUE_URL, str)
    assert cfg.BASE_URL.startswith("https://")
    assert "{n}" in cfg.CATALOGUE_URL


def test_numeric_constants():
    assert isinstance(cfg.REQUEST_DELAY_SECONDS, float)
    assert isinstance(cfg.REQUEST_TIMEOUT_SECONDS, int)
    assert isinstance(cfg.MAX_RETRIES, int)
    assert cfg.MAX_RETRIES > 0
    assert cfg.REQUEST_TIMEOUT_SECONDS > 0


def test_output_dir_is_str():
    assert isinstance(cfg.OUTPUT_DIR, str)
    assert cfg.OUTPUT_DIR  # not empty


def test_user_agent_non_empty():
    assert isinstance(cfg.USER_AGENT, str)
    assert len(cfg.USER_AGENT) > 0
