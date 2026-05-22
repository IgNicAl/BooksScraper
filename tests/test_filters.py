"""Tests for src.filters — pure filter functions on book listings."""
from types import SimpleNamespace
import pytest
from src.filters import (
    apply_all,
    filter_by_max_price,
    filter_by_max_rating,
    filter_by_min_price,
    filter_by_min_rating,
    filter_by_title_substring,
    filter_in_stock,
)


def book(**kwargs):
    defaults = dict(title="Default Title", price=10.0, rating=3, availability=5)
    defaults.update(kwargs)
    return SimpleNamespace(**defaults)


@pytest.fixture
def sample_books():
    return [
        book(title="Python Tricks", price=14.50, rating=5, availability=10),
        book(title="Clean Code", price=29.99, rating=4, availability=0),
        book(title="The Pragmatic Programmer", price=8.00, rating=5, availability=3),
        book(title="Refactoring", price=42.00, rating=2, availability=1),
        book(title="Code Complete", price=19.99, rating=1, availability=0),
    ]


def test_filter_by_min_rating_keeps_only_high(sample_books):
    result = filter_by_min_rating(sample_books, 4)
    assert len(result) == 3
    assert all(b.rating >= 4 for b in result)


def test_filter_by_max_rating_drops_high(sample_books):
    result = filter_by_max_rating(sample_books, 2)
    assert len(result) == 2
    assert all(b.rating <= 2 for b in result)


def test_filter_by_min_price_drops_cheap(sample_books):
    result = filter_by_min_price(sample_books, 20.00)
    assert len(result) == 2
    assert all(b.price >= 20.00 for b in result)


def test_filter_by_max_price_drops_expensive(sample_books):
    result = filter_by_max_price(sample_books, 15.00)
    assert len(result) == 2
    assert all(b.price <= 15.00 for b in result)


def test_filter_in_stock_drops_unavailable(sample_books):
    result = filter_in_stock(sample_books)
    assert len(result) == 3
    assert all(b.availability > 0 for b in result)


def test_filter_by_title_substring_case_insensitive(sample_books):
    result = filter_by_title_substring(sample_books, "code")
    titles = {b.title for b in result}
    assert titles == {"Clean Code", "Code Complete"}


def test_filter_by_title_substring_no_match(sample_books):
    assert filter_by_title_substring(sample_books, "nonexistent") == []


def test_filter_empty_input_returns_empty():
    assert filter_by_min_rating([], 5) == []
    assert filter_in_stock([]) == []
    assert filter_by_title_substring([], "x") == []


def test_apply_all_no_filters_returns_all(sample_books):
    result = apply_all(sample_books)
    assert len(result) == len(sample_books)


def test_apply_all_combined_filters(sample_books):
    result = apply_all(
        sample_books,
        min_rating=4,
        in_stock_only=True,
        max_price=20.00,
    )
    titles = {b.title for b in result}
    assert titles == {"Python Tricks", "The Pragmatic Programmer"}


def test_apply_all_impossible_filter_returns_empty(sample_books):
    assert apply_all(sample_books, min_rating=6) == []


def test_apply_all_title_filter_combined_with_rating(sample_books):
    result = apply_all(sample_books, title_contains="code", min_rating=3)
    titles = {b.title for b in result}
    assert titles == {"Clean Code"}
