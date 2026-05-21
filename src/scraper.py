"""Scraper orchestration for books.toscrape.com."""

import logging
import time
import urllib.robotparser

import requests
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from src.config import (
    BASE_URL,
    CATALOGUE_URL,
    MAX_RETRIES,
    REQUEST_DELAY_SECONDS,
    REQUEST_TIMEOUT_SECONDS,
    USER_AGENT,
)
from src.models import Book
from src.parser import parse_page

logger = logging.getLogger(__name__)


def _make_session() -> requests.Session:
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    return session


def _check_robots(session: requests.Session) -> bool:
    """Return True if BASE_URL is allowed by robots.txt; False otherwise."""
    robots_url = BASE_URL + "robots.txt"
    rp = urllib.robotparser.RobotFileParser()
    rp.set_url(robots_url)
    try:
        response = session.get(robots_url, timeout=REQUEST_TIMEOUT_SECONDS)
        response.raise_for_status()
        rp.parse(response.text.splitlines())
    except requests.RequestException as exc:
        logger.warning("Could not fetch robots.txt (%s) — assuming allowed", exc)
        return True

    allowed = rp.can_fetch(USER_AGENT, BASE_URL)
    if allowed:
        logger.info("robots.txt: crawling %s is ALLOWED", BASE_URL)
    else:
        logger.info("robots.txt: crawling %s is FORBIDDEN", BASE_URL)
    return allowed


@retry(
    stop=stop_after_attempt(MAX_RETRIES),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type(requests.RequestException),
    reraise=True,
)
def fetch_page(url: str, session: requests.Session) -> str | None:
    """Fetch a single catalogue page and return its HTML.

    Returns None on HTTP 404 (no retry).  Raises on other network errors
    (tenacity will retry up to MAX_RETRIES times).
    """
    response = session.get(url, timeout=REQUEST_TIMEOUT_SECONDS)
    if response.status_code == 404:
        return None
    response.raise_for_status()
    return response.text


def scrape_all_pages() -> list[Book]:
    """Crawl every catalogue page and return a consolidated list of Books.

    Raises RuntimeError if robots.txt forbids crawling.
    """
    session = _make_session()

    if not _check_robots(session):
        raise RuntimeError(f"robots.txt forbids crawling {BASE_URL}")

    all_books: list[Book] = []
    n = 1

    while True:
        page_url = CATALOGUE_URL.format(n=n)
        try:
            html = fetch_page(page_url, session)
        except requests.RequestException as exc:
            logger.error("Failed to fetch page %d (%s): %s", n, page_url, exc)
            break

        if html is None:
            logger.info("Page %d returned 404 — end of catalogue", n)
            break

        books = parse_page(html, page_url)
        all_books.extend(books)
        logger.info("Page %d scraped — %d books accumulated", n, len(all_books))

        time.sleep(REQUEST_DELAY_SECONDS)
        n += 1

    return all_books
