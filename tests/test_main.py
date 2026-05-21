"""Tests for src/__main__.py — scrape_all_pages and exporters are mocked."""

from unittest.mock import patch

import pytest

from src.__main__ import _setup_logging, main
from src.models import Book


def _make_book():
    return Book(
        title="Mock Book",
        price_gbp=9.99,
        rating=3,
        availability="In stock",
        thumbnail_url="https://example.com/img.jpg",
        detail_url="https://example.com/book",
        scraped_at="2026-05-20T00:00:00Z",
    )


# ---------------------------------------------------------------------------
# _setup_logging
# ---------------------------------------------------------------------------


def test_setup_logging_runs_without_error():
    """Just verify it doesn't raise; basicConfig is idempotent."""
    _setup_logging()  # should not raise


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------


def test_main_success(tmp_path):
    """main() happy path: scrape → export JSON + CSV, no sys.exit."""
    books = [_make_book()]

    with (
        patch("src.__main__.scrape_all_pages", return_value=books),
        patch("src.__main__.fetch_and_parse_detail", return_value={
            "description": "", "upc": "", "tax_gbp": 0.0,
            "num_reviews": 0, "category": "",
        }),
        patch("src.__main__.export_json") as mock_json,
        patch("src.__main__.export_csv") as mock_csv,
        patch("src.__main__.OUTPUT_DIR", str(tmp_path)),
    ):
        main(argv=[])  # argv=[] avoids pytest args bleeding into argparse

    mock_json.assert_called_once()
    mock_csv.assert_called_once()

    # paths contain the tmp output dir
    json_path = mock_json.call_args[0][1]
    csv_path = mock_csv.call_args[0][1]
    assert str(tmp_path) in json_path
    assert str(tmp_path) in csv_path


def test_main_scraper_failure_calls_sys_exit(tmp_path):
    """When scrape_all_pages raises, main must call sys.exit(1)."""
    with (
        patch("src.__main__.scrape_all_pages", side_effect=RuntimeError("boom")),
        patch("src.__main__.OUTPUT_DIR", str(tmp_path)),
        pytest.raises(SystemExit) as exc_info,
    ):
        main(argv=[])  # argv=[] avoids pytest args bleeding into argparse

    assert exc_info.value.code == 1
