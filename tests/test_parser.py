"""Tests for src/parser.py — all pure functions, no I/O."""

import pytest
from bs4 import BeautifulSoup

from src.parser import (
    parse_availability,
    parse_book,
    parse_detail_url,
    parse_page,
    parse_price,
    parse_rating,
    parse_thumbnail,
    parse_title,
)

BASE_URL = "https://books.toscrape.com/"

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_ARTICLE_TEMPLATE = """
<article class="product_pod">
    <div class="image_container">
        <img src="../../media/cache/img.jpg" alt="{title}" class="thumbnail">
    </div>
    <p class="star-rating {rating_class}"><i class="icon-star"></i></p>
    <h3><a href="catalogue/test-book_1/index.html" title="{title}">{title_short}</a></h3>
    <div class="product_price">
        <p class="price_color">£{price}</p>
        <p class="instock availability">In stock</p>
    </div>
</article>
"""

_PAGE_TEMPLATE = """
<html><body>
<div class="col-sm-8 col-md-9">
{articles}
</div>
</body></html>
"""


def _make_article(title="Test Book", price="12.99", rating_class="Three"):
    html = _ARTICLE_TEMPLATE.format(
        title=title,
        title_short=title[:20],
        price=price,
        rating_class=rating_class,
    )
    soup = BeautifulSoup(html, "lxml")
    return soup.select_one("article.product_pod")


def _make_page_html(n=2):
    articles = "\n".join(
        _ARTICLE_TEMPLATE.format(
            title=f"Book {i}",
            title_short=f"Book {i}",
            price=f"{i * 5}.99",
            rating_class="Two",
        )
        for i in range(1, n + 1)
    )
    return _PAGE_TEMPLATE.format(articles=articles)


# ---------------------------------------------------------------------------
# parse_rating
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "css_class,expected",
    [
        ("One", 1),
        ("Two", 2),
        ("Three", 3),
        ("Four", 4),
        ("Five", 5),
    ],
)
def test_parse_rating_known_classes(css_class, expected):
    article = _make_article(rating_class=css_class)
    assert parse_rating(article) == expected


def test_parse_rating_unknown_class_returns_zero():
    article = _make_article(rating_class="Unknown")
    assert parse_rating(article) == 0


def test_parse_rating_missing_element_returns_zero():
    soup = BeautifulSoup("<article class='product_pod'></article>", "lxml")
    article = soup.select_one("article.product_pod")
    assert parse_rating(article) == 0


# ---------------------------------------------------------------------------
# parse_price
# ---------------------------------------------------------------------------


def test_parse_price_normal():
    article = _make_article(price="51.77")
    assert parse_price(article) == pytest.approx(51.77)


def test_parse_price_with_encoding_artefact():
    html = "<article class='product_pod'><p class='price_color'>Â£9.99</p></article>"
    soup = BeautifulSoup(html, "lxml")
    article = soup.select_one("article.product_pod")
    assert parse_price(article) == pytest.approx(9.99)


def test_parse_price_missing_element_returns_zero():
    soup = BeautifulSoup("<article class='product_pod'></article>", "lxml")
    article = soup.select_one("article.product_pod")
    assert parse_price(article) == 0.0


def test_parse_price_invalid_text_returns_zero():
    html = "<article class='product_pod'><p class='price_color'>N/A</p></article>"
    soup = BeautifulSoup(html, "lxml")
    article = soup.select_one("article.product_pod")
    assert parse_price(article) == 0.0


# ---------------------------------------------------------------------------
# parse_title
# ---------------------------------------------------------------------------


def test_parse_title_present():
    article = _make_article(title="A Light in the Attic")
    # title attribute is set to the full title
    assert "A Light in the Attic" == parse_title(article)


def test_parse_title_missing_anchor():
    soup = BeautifulSoup("<article class='product_pod'><h3></h3></article>", "lxml")
    article = soup.select_one("article.product_pod")
    assert parse_title(article) == ""


# ---------------------------------------------------------------------------
# parse_availability
# ---------------------------------------------------------------------------


def test_parse_availability_instock():
    article = _make_article()
    assert parse_availability(article) == "In stock"


def test_parse_availability_missing_element():
    soup = BeautifulSoup("<article class='product_pod'></article>", "lxml")
    article = soup.select_one("article.product_pod")
    assert parse_availability(article) == "Out of stock"


def test_parse_availability_empty_text():
    html = "<article class='product_pod'><p class='instock availability'>   </p></article>"
    soup = BeautifulSoup(html, "lxml")
    article = soup.select_one("article.product_pod")
    assert parse_availability(article) == "Out of stock"


# ---------------------------------------------------------------------------
# parse_thumbnail
# ---------------------------------------------------------------------------


def test_parse_thumbnail_builds_absolute_url():
    article = _make_article()
    url = parse_thumbnail(article, BASE_URL)
    assert url.startswith("https://")
    assert "media/cache" in url


def test_parse_thumbnail_missing_img():
    soup = BeautifulSoup(
        "<article class='product_pod'><div class='image_container'></div></article>",
        "lxml",
    )
    article = soup.select_one("article.product_pod")
    assert parse_thumbnail(article, BASE_URL) == ""


# ---------------------------------------------------------------------------
# parse_detail_url
# ---------------------------------------------------------------------------


def test_parse_detail_url_builds_absolute_url():
    article = _make_article()
    url = parse_detail_url(article, BASE_URL)
    assert url.startswith("https://")
    assert "catalogue" in url


def test_parse_detail_url_missing_anchor():
    soup = BeautifulSoup("<article class='product_pod'><h3></h3></article>", "lxml")
    article = soup.select_one("article.product_pod")
    assert parse_detail_url(article, BASE_URL) == ""


# ---------------------------------------------------------------------------
# parse_book
# ---------------------------------------------------------------------------


def test_parse_book_returns_book_instance():
    from src.models import Book

    article = _make_article(title="My Book", price="7.99", rating_class="Four")
    book = parse_book(article, BASE_URL)
    assert isinstance(book, Book)
    assert book.title == "My Book"
    assert book.price_gbp == pytest.approx(7.99)
    assert book.rating == 4
    assert book.scraped_at  # non-empty ISO timestamp


# ---------------------------------------------------------------------------
# parse_page
# ---------------------------------------------------------------------------


def test_parse_page_returns_list_of_books():
    html = _make_page_html(n=3)
    books = parse_page(html, BASE_URL)
    assert len(books) == 3


def test_parse_page_empty_page():
    html = "<html><body></body></html>"
    books = parse_page(html, BASE_URL)
    assert books == []
