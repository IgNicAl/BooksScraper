"""Pure filter functions applied to scraped Book listings BEFORE detail fetch and LLM enrichment.

Operates on lightweight listing-page Book objects (title, price, rating, availability)
to minimize HTTP requests and LLM token cost on downstream stages.
"""
from __future__ import annotations
from typing import Iterable
from src.models import Book


def filter_by_min_rating(books: Iterable[Book], min_rating: int) -> list[Book]:
    return [b for b in books if b.rating >= min_rating]


def filter_by_max_rating(books: Iterable[Book], max_rating: int) -> list[Book]:
    return [b for b in books if b.rating <= max_rating]


def filter_by_min_price(books: Iterable[Book], min_price: float) -> list[Book]:
    # Book.price_gbp in models.py diverges from assumed Book.price
    return [b for b in books if getattr(b, "price", getattr(b, "price_gbp", 0.0)) >= min_price]


def filter_by_max_price(books: Iterable[Book], max_price: float) -> list[Book]:
    # Book.price_gbp in models.py diverges from assumed Book.price
    return [b for b in books if getattr(b, "price", getattr(b, "price_gbp", 0.0)) <= max_price]


def filter_in_stock(books: Iterable[Book]) -> list[Book]:
    # Book.availability in models.py is str ("In stock") instead of assumed int (qty)
    return [
        b
        for b in books
        if (
            "in stock" in b.availability.lower()
            if isinstance(getattr(b, "availability", 0), str)
            else getattr(b, "availability", 0) > 0
        )
    ]


def filter_by_title_substring(books: Iterable[Book], needle: str) -> list[Book]:
    needle_lower = needle.lower()
    return [b for b in books if needle_lower in b.title.lower()]


def apply_all(
    books: Iterable[Book],
    *,
    min_rating: int | None = None,
    max_rating: int | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    in_stock_only: bool = False,
    title_contains: str | None = None,
) -> list[Book]:
    """Apply all configured filters sequentially. None/False values are skipped."""
    result = list(books)
    if min_rating is not None:
        result = filter_by_min_rating(result, min_rating)
    if max_rating is not None:
        result = filter_by_max_rating(result, max_rating)
    if min_price is not None:
        result = filter_by_min_price(result, min_price)
    if max_price is not None:
        result = filter_by_max_price(result, max_price)
    if in_stock_only:
        result = filter_in_stock(result)
    if title_contains:
        result = filter_by_title_substring(result, title_contains)
    return result
