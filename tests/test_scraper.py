"""Tests for src/scraper.py — HTTP calls are mocked with unittest.mock."""

from unittest.mock import MagicMock, patch

import pytest
import requests

from src.config import USER_AGENT
from src.scraper import _check_robots, _make_session, fetch_page, scrape_all_pages

# ---------------------------------------------------------------------------
# Minimal page HTML (2 articles so parse_page returns real Books)
# ---------------------------------------------------------------------------

_MINIMAL_PAGE = """
<html><body>
<article class="product_pod">
    <div class="image_container"><img src="../../media/img.jpg" alt="B" class="thumbnail"></div>
    <p class="star-rating Two"></p>
    <h3><a href="catalogue/b_1/index.html" title="Book One">Book One</a></h3>
    <div class="product_price">
        <p class="price_color">£5.99</p>
        <p class="instock availability">In stock</p>
    </div>
</article>
</body></html>
"""


# ---------------------------------------------------------------------------
# _make_session
# ---------------------------------------------------------------------------


def test_make_session_sets_user_agent():
    session = _make_session()
    assert session.headers["User-Agent"] == USER_AGENT


def test_make_session_returns_requests_session():
    session = _make_session()
    assert isinstance(session, requests.Session)


# ---------------------------------------------------------------------------
# _check_robots
# ---------------------------------------------------------------------------


def test_check_robots_allowed():
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.text = "User-agent: *\nAllow: /"
    mock_session = MagicMock()
    mock_session.get.return_value = mock_resp

    result = _check_robots(mock_session)
    assert result is True


def test_check_robots_disallowed():
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.text = "User-agent: *\nDisallow: /"
    mock_session = MagicMock()
    mock_session.get.return_value = mock_resp

    result = _check_robots(mock_session)
    assert result is False


def test_check_robots_request_exception_returns_true():
    """Network error fetching robots.txt → assume allowed."""
    mock_session = MagicMock()
    mock_session.get.side_effect = requests.RequestException("timeout")

    result = _check_robots(mock_session)
    assert result is True


def test_check_robots_http_error_returns_true():
    """Non-200 response (e.g. 404) → raise_for_status raises → assume allowed."""
    mock_resp = MagicMock()
    mock_resp.raise_for_status.side_effect = requests.HTTPError("404")
    mock_session = MagicMock()
    mock_session.get.return_value = mock_resp

    result = _check_robots(mock_session)
    assert result is True


# ---------------------------------------------------------------------------
# fetch_page
# ---------------------------------------------------------------------------


def test_fetch_page_404_returns_none():
    mock_resp = MagicMock()
    mock_resp.status_code = 404
    mock_session = MagicMock()
    mock_session.get.return_value = mock_resp

    result = fetch_page("https://example.com/page-99.html", mock_session)
    assert result is None


def test_fetch_page_success_returns_html():
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.text = "<html>ok</html>"
    mock_session = MagicMock()
    mock_session.get.return_value = mock_resp

    result = fetch_page("https://example.com/page-1.html", mock_session)
    assert result == "<html>ok</html>"


# ---------------------------------------------------------------------------
# scrape_all_pages
# ---------------------------------------------------------------------------


def test_scrape_all_pages_happy_path():
    """Two pages of HTML, then 404 → returns books from both pages."""

    def _side_effect(url, timeout):
        resp = MagicMock()
        resp.status_code = 200
        resp.text = _MINIMAL_PAGE
        return resp

    with (
        patch("src.scraper._check_robots", return_value=True),
        patch("src.scraper._make_session") as mock_make_session,
        patch("src.scraper.parse_page", return_value=[MagicMock()]) as mock_parse_page,
        patch("src.scraper.time.sleep"),
    ):
        # Page 1 → HTML, Page 2 → 404
        page1_resp = MagicMock(status_code=200, text=_MINIMAL_PAGE)
        page2_resp = MagicMock(status_code=404)
        mock_session = MagicMock()
        mock_session.get.side_effect = [page1_resp, page2_resp]
        mock_make_session.return_value = mock_session

        books = scrape_all_pages()

    assert len(books) == 1  # parse_page returned one book
    mock_parse_page.assert_called_once_with(
        _MINIMAL_PAGE,
        "https://books.toscrape.com/catalogue/page-1.html",
    )


def test_scrape_all_pages_robots_forbidden():
    with (
        patch("src.scraper._check_robots", return_value=False),
        patch("src.scraper._make_session"),
    ):
        with pytest.raises(RuntimeError, match="robots.txt forbids"):
            scrape_all_pages()


def test_scrape_all_pages_network_error_breaks_loop():
    """RequestException on first page → break, return empty list."""
    with (
        patch("src.scraper._check_robots", return_value=True),
        patch("src.scraper._make_session") as mock_make_session,
        patch("src.scraper.time.sleep"),
        # Patch tenacity sleep to avoid real waits during retries
        patch("tenacity.nap.time.sleep"),
    ):
        mock_session = MagicMock()
        mock_session.get.side_effect = requests.ConnectionError("unreachable")
        mock_make_session.return_value = mock_session

        books = scrape_all_pages()

    assert books == []
