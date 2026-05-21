"""Tests for src/detail_scraper.py — all tests are pure (fixture-based, no network)."""

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from src.detail_scraper import fetch_and_parse_detail, parse_detail

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "sample_detail.html"


@pytest.fixture(scope="module")
def detail_html() -> str:
    return FIXTURE_PATH.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def parsed(detail_html: str) -> dict:
    return parse_detail(detail_html)


# ---------------------------------------------------------------------------
# 1. description
# ---------------------------------------------------------------------------

def test_parse_description_extracted(parsed: dict) -> None:
    desc = parsed["description"]
    assert isinstance(desc, str)
    assert len(desc) > 0, "description must be non-empty"
    assert "A Light in the Attic" in desc


# ---------------------------------------------------------------------------
# 2. upc
# ---------------------------------------------------------------------------

def test_parse_upc_from_table(parsed: dict) -> None:
    assert parsed["upc"] == "a897fe39b1053632"


# ---------------------------------------------------------------------------
# 3. tax_gbp
# ---------------------------------------------------------------------------

def test_parse_tax_gbp_from_table(parsed: dict) -> None:
    assert isinstance(parsed["tax_gbp"], float)
    assert parsed["tax_gbp"] == 0.0


def test_parse_tax_gbp_mojibake_pound_sign() -> None:
    html = """
    <html><body>
      <table class="table-striped"><tr><th>Tax</th><td>Â£0.00</td></tr></table>
    </body></html>
    """
    assert parse_detail(html)["tax_gbp"] == 0.0


# ---------------------------------------------------------------------------
# 4. num_reviews
# ---------------------------------------------------------------------------

def test_parse_num_reviews_from_table(parsed: dict) -> None:
    assert isinstance(parsed["num_reviews"], int)
    assert parsed["num_reviews"] == 0


# ---------------------------------------------------------------------------
# 5. category
# ---------------------------------------------------------------------------

def test_parse_category_from_breadcrumb(parsed: dict) -> None:
    assert parsed["category"] == "Poetry"


# ---------------------------------------------------------------------------
# Edge-cases
# ---------------------------------------------------------------------------

def test_parse_detail_returns_dict_with_expected_keys(parsed: dict) -> None:
    assert set(parsed.keys()) == {
        "description",
        "upc",
        "tax_gbp",
        "num_reviews",
        "category",
    }


def test_parse_detail_empty_html_returns_defaults() -> None:
    result = parse_detail("<html><body></body></html>")
    assert result == {
        "description": "",
        "upc": "",
        "tax_gbp": 0.0,
        "num_reviews": 0,
        "category": "",
    }


def test_parse_detail_missing_description_div() -> None:
    html = """
    <html><body>
      <table class="table-striped"><tr><th>UPC</th><td>abc123</td></tr></table>
      <ul class="breadcrumb">
        <li><a>Home</a></li><li><a>Books</a></li><li><a>Fiction</a></li>
      </ul>
    </body></html>
    """
    result = parse_detail(html)
    assert result["description"] == ""
    assert result["upc"] == "abc123"
    assert result["category"] == "Fiction"


def test_fetch_and_parse_detail_uses_fetch_page(detail_html: str) -> None:
    session = MagicMock()
    # Patch fetch_page at the module level used by detail_scraper
    import src.detail_scraper as ds
    original = ds.fetch_page
    try:
        ds.fetch_page = MagicMock(return_value=detail_html)
        result = fetch_and_parse_detail("https://example.com/book", session)
        assert result["upc"] == "a897fe39b1053632"
        assert result["category"] == "Poetry"
    finally:
        ds.fetch_page = original


def test_fetch_and_parse_detail_404_returns_defaults() -> None:
    session = MagicMock()
    import src.detail_scraper as ds
    original = ds.fetch_page
    try:
        ds.fetch_page = MagicMock(return_value=None)
        result = fetch_and_parse_detail("https://example.com/missing", session)
        assert result == {
            "description": "",
            "upc": "",
            "tax_gbp": 0.0,
            "num_reviews": 0,
            "category": "",
        }
    finally:
        ds.fetch_page = original
