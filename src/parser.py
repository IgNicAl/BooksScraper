"""HTML parsing utilities for books.toscrape.com — all functions are pure (no I/O, no network)."""

import logging
from datetime import UTC, datetime
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from src.models import Book

logger = logging.getLogger(__name__)

_RATING_MAP = {
    "One": 1,
    "Two": 2,
    "Three": 3,
    "Four": 4,
    "Five": 5,
}


def parse_rating(article) -> int:
    """Map star-rating CSS class (One..Five) to an integer 1-5; return 0 if absent."""
    el = article.select_one("p.star-rating")
    if el is None:
        logger.warning("star-rating element not found in article")
        return 0
    for css_class in el.get("class", []):
        if css_class in _RATING_MAP:
            return _RATING_MAP[css_class]
    return 0


def parse_price(article) -> float:
    """Extract price as float, stripping £ / Â£ artefacts; return 0.0 if absent."""
    el = article.select_one("p.price_color")
    if el is None:
        return 0.0
    raw = el.get_text(strip=True)
    cleaned = raw.replace("Â£", "").replace("£", "").strip()
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def parse_title(article) -> str:
    """Return the book title from the <a> title attribute inside <h3>; return '' if absent."""
    el = article.select_one("h3 > a")
    if el is None:
        return ""
    return el.get("title", "")


def parse_availability(article) -> str:
    """Return stripped availability text; fall back to 'Out of stock' if element is absent."""
    el = article.select_one("p.instock.availability")
    if el is None:
        return "Out of stock"
    return el.get_text(strip=True) or "Out of stock"


def parse_thumbnail(article, base_url: str) -> str:
    """Build absolute thumbnail URL by joining img src with base_url."""
    el = article.select_one("div.image_container img")
    if el is None:
        return ""
    return urljoin(base_url, el.get("src", ""))


def parse_detail_url(article, base_url: str) -> str:
    """Build absolute detail-page URL by joining the <h3> anchor href with base_url."""
    el = article.select_one("h3 > a")
    if el is None:
        return ""
    return urljoin(base_url, el.get("href", ""))


def parse_book(article, base_url: str) -> Book:
    """Orchestrate individual parsers and return a fully populated Book dataclass."""
    return Book(
        title=parse_title(article),
        price_gbp=parse_price(article),
        rating=parse_rating(article),
        availability=parse_availability(article),
        thumbnail_url=parse_thumbnail(article, base_url),
        detail_url=parse_detail_url(article, base_url),
        scraped_at=datetime.now(UTC).isoformat(),
    )


def parse_page(html: str, base_url: str) -> list[Book]:
    """Parse a catalogue page HTML string and return a list of Book objects."""
    soup = BeautifulSoup(html, "lxml")
    articles = soup.select("article.product_pod")
    return [parse_book(article, base_url) for article in articles]
