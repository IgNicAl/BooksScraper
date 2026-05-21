import csv
import json

from src.exporter import export_csv, export_json
from src.models import Book


def _make_book(**kwargs) -> Book:
    defaults = dict(
        title="Test Book",
        price_gbp=9.99,
        rating=3,
        availability="In stock",
        thumbnail_url="https://example.com/thumb.jpg",
        detail_url="https://example.com/book",
        scraped_at="2026-05-20T00:00:00Z",
    )
    defaults.update(kwargs)
    return Book(**defaults)


def _sample_books(n: int = 3) -> list[Book]:
    return [_make_book(title=f"Book {i}", price_gbp=float(i) + 0.99) for i in range(1, n + 1)]


# ---------------------------------------------------------------------------
# 1. JSON round-trip
# ---------------------------------------------------------------------------


def test_export_json_roundtrip(tmp_path):
    books = _sample_books(3)
    out = str(tmp_path / "books.json")
    export_json(books, out)

    with open(out, encoding="utf-8") as f:
        data = json.load(f)

    assert len(data) == len(books)
    for original, loaded in zip(books, data, strict=True):
        assert loaded == original.to_dict()


# ---------------------------------------------------------------------------
# 2. CSV header + rows
# ---------------------------------------------------------------------------


def test_export_csv_has_correct_header_and_rows(tmp_path):
    n = 5
    books = _sample_books(n)
    out = str(tmp_path / "books.csv")
    export_csv(books, out)

    with open(out, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    expected_fields = list(books[0].to_dict().keys())
    assert list(reader.fieldnames) == expected_fields  # header correct
    assert len(rows) == n  # N data rows (header not counted)
    assert rows[0]["title"] == "Book 1"
    assert rows[-1]["title"] == f"Book {n}"


# ---------------------------------------------------------------------------
# 3. JSON preserves unicode
# ---------------------------------------------------------------------------


def test_export_json_preserves_unicode(tmp_path):
    title = "Crème Brûlée"
    book = _make_book(title=title)
    out = str(tmp_path / "unicode.json")
    export_json([book], out)

    raw = open(out, encoding="utf-8").read()
    assert title in raw  # ensure_ascii=False keeps real chars, not \uXXXX

    data = json.loads(raw)
    assert data[0]["title"] == title


# ---------------------------------------------------------------------------
# 4. CSV uses UTF-8 BOM
# ---------------------------------------------------------------------------


def test_export_csv_uses_utf8_bom(tmp_path):
    out = str(tmp_path / "bom.csv")
    export_csv(_sample_books(1), out)

    with open(out, "rb") as f:
        header = f.read(3)

    assert header == b"\xef\xbb\xbf", f"Expected UTF-8 BOM, got {header!r}"
