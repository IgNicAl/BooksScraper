"""Detail-page parser for books.toscrape.com — all parsing is pure (no I/O)."""

import logging

from bs4 import BeautifulSoup

from src.scraper import fetch_page

logger = logging.getLogger(__name__)

_TABLE_KEY_MAP = {
    "UPC": "upc",
    "Tax": "tax_gbp",
    "Number of reviews": "num_reviews",
}


def parse_detail(html: str) -> dict:
    """Parse a book detail page and return a dict with enrichment fields.

    Keys returned: description, upc, tax_gbp, num_reviews, category.
    All values default to their zero-value (empty string / 0 / 0.0) when absent.
    """
    soup = BeautifulSoup(html, "lxml")
    result: dict = {
        "description": "",
        "upc": "",
        "tax_gbp": 0.0,
        "num_reviews": 0,
        "category": "",
    }

    # --- description ---
    desc_div = soup.select_one("div#product_description")
    if desc_div is not None:
        p = desc_div.find_next_sibling("p")
        if p is not None:
            result["description"] = p.get_text(strip=True)

    # --- table fields ---
    for row in soup.select("table.table-striped tr"):
        th = row.select_one("th")
        td = row.select_one("td")
        if th is None or td is None:
            continue
        key = th.get_text(strip=True)
        raw = td.get_text(strip=True)
        if key == "UPC":
            result["upc"] = raw
        elif key == "Tax":
            cleaned = raw.replace("£", "").replace("Â£", "").strip()
            try:
                result["tax_gbp"] = float(cleaned)
            except ValueError:
                logger.warning("Could not parse Tax value: %r", raw)
        elif key == "Number of reviews":
            try:
                result["num_reviews"] = int(raw)
            except ValueError:
                logger.warning("Could not parse Number of reviews: %r", raw)

    # --- category (breadcrumb 3rd item) ---
    cat_el = soup.select_one("ul.breadcrumb li:nth-child(3) a")
    if cat_el is not None:
        result["category"] = cat_el.get_text(strip=True)

    return result


def fetch_and_parse_detail(url: str, session) -> dict:
    """Fetch *url* with *session* and return ``parse_detail`` output.

    Returns an empty dict (all zero-values) when the page cannot be fetched.
    """
    html = fetch_page(url, session)
    if html is None:
        logger.warning("Detail page not found (404): %s", url)
        return {
            "description": "",
            "upc": "",
            "tax_gbp": 0.0,
            "num_reviews": 0,
            "category": "",
        }
    return parse_detail(html)
