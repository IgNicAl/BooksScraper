"""Tests for src/ui.py — progress UI helpers."""

import sys
from unittest.mock import patch

from src.ui import (
    NullPipelineUI,
    PipelineUI,
    SilentPipelineUI,
    create_pipeline_ui,
    is_rich_enabled,
)


def test_is_rich_enabled_false_with_no_color(monkeypatch):
    monkeypatch.setenv("NO_COLOR", "1")
    assert is_rich_enabled() is False


def test_is_rich_enabled_false_with_plain_ui(monkeypatch):
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setenv("SCRAPER_PLAIN_UI", "1")
    assert is_rich_enabled() is False


def test_is_rich_enabled_true_by_default(monkeypatch):
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.delenv("SCRAPER_PLAIN_UI", raising=False)
    assert is_rich_enabled() is True


def test_null_pipeline_ui_lifecycle(capsys):
    ui = NullPipelineUI()
    ui.note_ok("ok")
    ui.note_warning("warn")
    ui.start_catalogue()
    ui.update_catalogue(1, 20)
    ui.finish_catalogue(50, 1000)
    ui.start_details(3)
    ui.advance_details()
    ui.finish_details()
    ui.start_ai(3)
    ui.advance_ai(cached=True)
    ui.finish_ai()
    ui.finish_export(["out.json", "out.csv"])
    ui.print_summary(3, 1.5, 2.0)
    err = capsys.readouterr().err
    assert "ok" in err
    assert "warn" in err
    assert "Concluído" in err


def test_create_pipeline_ui_uses_silent_when_logs():
    ui = create_pipeline_ui(logs=True)
    assert isinstance(ui, SilentPipelineUI)


def test_create_pipeline_ui_uses_null_when_plain():
    with patch("src.ui.is_rich_enabled", return_value=False):
        ui = create_pipeline_ui(logs=False)
    assert isinstance(ui, NullPipelineUI)


def test_create_pipeline_ui_uses_rich_by_default():
    with patch("src.ui.is_rich_enabled", return_value=True):
        with patch.object(sys.stderr, "isatty", return_value=True):
            ui = create_pipeline_ui(logs=False)
    assert isinstance(ui, PipelineUI)


def test_create_pipeline_ui_uses_rich_without_tty():
    """Docker/non-TTY still uses Rich bars (force_terminal on Console)."""
    with patch("src.ui.is_rich_enabled", return_value=True):
        with patch.object(sys.stderr, "isatty", return_value=False):
            ui = create_pipeline_ui(logs=False)
    assert isinstance(ui, PipelineUI)


def test_pipeline_ui_catalogue_and_summary():
    ui = PipelineUI()
    ui.note_ok("teste")
    ui.start_catalogue()
    ui.update_catalogue(1, 20)
    ui.finish_catalogue(1, 20)
    ui.finish_export(["books.json"])
    ui.print_summary(3, 2.5, 1.2)
