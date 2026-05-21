import csv
import json
import logging
from dataclasses import fields
from pathlib import Path

from src.models import Book

logger = logging.getLogger(__name__)


def _ensure_parent(path: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)


def export_json(books: list[Book], path: str) -> None:
    _ensure_parent(path)
    with open(path, "w", encoding="utf-8") as f:
        json.dump([b.to_dict() for b in books], f, indent=2, ensure_ascii=False)
    logger.info("Exported %d books → %s", len(books), path)


def export_csv(books: list[Book], path: str) -> None:
    _ensure_parent(path)
    fieldnames = [f.name for f in fields(Book)]
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, quoting=csv.QUOTE_MINIMAL)
        writer.writeheader()
        writer.writerows(b.to_dict() for b in books)
    logger.info("Exported %d books → %s", len(books), path)
