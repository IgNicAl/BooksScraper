"""Tests for src/__main__.py — scrape_all_pages and exporters are mocked."""

from unittest.mock import patch

import pytest

from src.ai_extractor import GeminiApiKeyError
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
        patch("src.__main__.validate_gemini_api_key", return_value=False),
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
        patch("src.__main__.validate_gemini_api_key", return_value=False),
        patch("src.__main__.scrape_all_pages", side_effect=RuntimeError("boom")),
        patch("src.__main__.OUTPUT_DIR", str(tmp_path)),
        pytest.raises(SystemExit) as exc_info,
    ):
        main(argv=[])  # argv=[] avoids pytest args bleeding into argparse

    assert exc_info.value.code == 1


def test_main_validates_before_scrape_when_ai_and_key_set(tmp_path, monkeypatch):
    """With AI enabled, validate runs before scrape_all_pages."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    books = [_make_book()]
    call_order = []

    def _validate():
        call_order.append("validate")
        return True

    def _scrape():
        call_order.append("scrape")
        return books

    with (
        patch("src.__main__.validate_gemini_api_key", side_effect=_validate),
        patch("src.__main__.scrape_all_pages", side_effect=_scrape),
        patch("src.__main__.fetch_and_parse_detail", return_value={
            "description": "", "upc": "", "tax_gbp": 0.0,
            "num_reviews": 0, "category": "",
        }),
        patch("src.__main__.export_json"),
        patch("src.__main__.export_csv"),
        patch("src.__main__.OUTPUT_DIR", str(tmp_path)),
    ):
        main(argv=[])

    assert call_order == ["validate", "scrape"]


def test_main_skips_validation_with_no_ai(tmp_path):
    """--no-ai must not call validate_gemini_api_key."""
    books = [_make_book()]

    with (
        patch("src.__main__.validate_gemini_api_key") as mock_validate,
        patch("src.__main__.scrape_all_pages", return_value=books),
        patch("src.__main__.export_json"),
        patch("src.__main__.export_csv"),
        patch("src.__main__.OUTPUT_DIR", str(tmp_path)),
    ):
        main(argv=["--no-ai"])

    mock_validate.assert_not_called()


def test_main_exits_on_invalid_key(tmp_path):
    """Invalid API key stops the pipeline before scraping."""
    with (
        patch(
            "src.__main__.validate_gemini_api_key",
            side_effect=GeminiApiKeyError("GEMINI_API_KEY inválida"),
        ),
        patch("src.__main__.scrape_all_pages") as mock_scrape,
        patch("src.__main__.OUTPUT_DIR", str(tmp_path)),
        pytest.raises(SystemExit) as exc_info,
    ):
        main(argv=[])

    mock_scrape.assert_not_called()
    assert exc_info.value.code == 1


def test_main_category_filtering(tmp_path):
    """Verify that books are filtered when --category is passed."""
    book1 = _make_book()
    book1.title = "Poetry Book"

    book2 = _make_book()
    book2.title = "Fiction Book"
    book2.detail_url = "https://example.com/fiction"

    books = [book1, book2]

    # Side effect for fetch_and_parse_detail to assign different categories
    def _fetch_detail(url, session):
        if "fiction" in url:
            return {"description": "desc", "upc": "1", "tax_gbp": 0.0, "num_reviews": 0, "category": "Fiction"}
        return {"description": "desc", "upc": "2", "tax_gbp": 0.0, "num_reviews": 0, "category": "Poetry"}

    with (
        patch("src.__main__.validate_gemini_api_key", return_value=False),
        patch("src.__main__.scrape_all_pages", return_value=books),
        patch("src.__main__.fetch_and_parse_detail", side_effect=_fetch_detail),
        patch("src.__main__.export_json") as mock_json,
        patch("src.__main__.export_csv") as mock_csv,
        patch("src.__main__.OUTPUT_DIR", str(tmp_path)),
    ):
        main(argv=["--category", "poetry", "--no-ai"])

    mock_json.assert_called_once()
    mock_csv.assert_called_once()

    filtered_books = mock_json.call_args[0][0]
    assert len(filtered_books) == 1
    assert filtered_books[0].title == "Poetry Book"
    assert filtered_books[0].category == "Poetry"


def test_main_category_with_no_details_warning(tmp_path):
    """Verify category filtering warns when combined with --no-details."""
    books = [_make_book()]

    with (
        patch("src.__main__.validate_gemini_api_key", return_value=False),
        patch("src.__main__.scrape_all_pages", return_value=books),
        patch("src.__main__.export_json") as mock_json,
        patch("src.__main__.export_csv"),
        patch("src.__main__.OUTPUT_DIR", str(tmp_path)),
        patch("src.__main__.logger") as mock_logger,
    ):
        main(argv=["--category", "poetry", "--no-details", "--no-ai"])

    # Verify a warning was logged
    mock_logger.warning.assert_called()
    # If no details scraped, book.category remains empty, so filtering empty list results in 0 books
    filtered_books = mock_json.call_args[0][0]
    assert len(filtered_books) == 0

