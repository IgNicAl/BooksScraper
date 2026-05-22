import argparse
import logging
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

from src.ai_extractor import (
    GeminiApiKeyError,
    enrich_with_llm,
    validate_gemini_api_key,
)

load_dotenv()
from src.config import OUTPUT_DIR
from src.detail_scraper import fetch_and_parse_detail
from src.exporter import export_csv, export_json
from src.scraper import _make_session, scrape_all_pages
from src.filters import apply_all

logger = logging.getLogger(__name__)

_LOG_EVERY = 50


def _setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )


def _parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="books.toscrape.com scraper")
    parser.add_argument(
        "--no-ai",
        action="store_true",
        default=False,
        help="Skip LLM enrichment calls",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        metavar="N",
        help="Process only N books (debug)",
    )
    parser.add_argument(
        "--no-details",
        action="store_true",
        default=False,
        help="Skip detail-page scraping",
    )
    parser.add_argument(
        "--category",
        type=str,
        default=None,
        help="Filter books by a specific category (case-insensitive)",
    )
    parser.add_argument("--min-rating", type=int, default=None, metavar="N",
                        help="Keep only books with rating >= N (1-5)")
    parser.add_argument("--max-rating", type=int, default=None, metavar="N",
                        help="Keep only books with rating <= N (1-5)")
    parser.add_argument("--min-price", type=float, default=None, metavar="X",
                        help="Keep only books with price >= X")
    parser.add_argument("--max-price", type=float, default=None, metavar="X",
                        help="Keep only books with price <= X")
    parser.add_argument("--in-stock-only", action="store_true",
                        help="Keep only books with availability > 0")
    parser.add_argument("--title-contains", type=str, default=None, metavar="S",
                        help="Keep only books whose title contains S (case-insensitive)")
    return parser.parse_args(argv)


def main(argv=None) -> None:
    _setup_logging()
    args = _parse_args(argv)

    output_dir = Path(OUTPUT_DIR)
    output_dir.mkdir(parents=True, exist_ok=True)

    start = time.perf_counter()
    try:
        if not args.no_ai:
            if not validate_gemini_api_key():
                logger.warning("GEMINI_API_KEY ausente — etapa AI será ignorada")

        # 1. Scrape listing
        books = scrape_all_pages()
        before = len(books)
        books = apply_all(
            books,
            min_rating=args.min_rating,
            max_rating=args.max_rating,
            min_price=args.min_price,
            max_price=args.max_price,
            in_stock_only=args.in_stock_only,
            title_contains=args.title_contains,
        )
        after = len(books)
        if after != before:
            logger.info(f"Filters applied: {before} → {after} books")

        # 2. Optional limit
        if args.limit is not None:
            books = books[: args.limit]
            logger.info("--limit %d: processing %d books", args.limit, len(books))

        # 3. Detail scraping
        if not args.no_details:
            session = _make_session()
            for i, book in enumerate(books):
                detail = fetch_and_parse_detail(book.detail_url, session)
                book.description = detail.get("description", "")
                book.upc = detail.get("upc", "")
                book.tax_gbp = detail.get("tax_gbp", 0.0)
                book.num_reviews = detail.get("num_reviews", 0)
                book.category = detail.get("category", "")
                if (i + 1) % _LOG_EVERY == 0:
                    logger.info("Detail-scraped %d / %d books", i + 1, len(books))
            logger.info("Detail scraping complete for %d books", len(books))

        if args.category:
            if args.no_details:
                logger.warning(
                    "A flag --category foi fornecida junto com --no-details. "
                    "Sem raspar detalhes, a categoria não é identificada e o filtro resultará em 0 livros."
                )
            original_count = len(books)
            books = [b for b in books if b.category.lower() == args.category.lower()]
            logger.info(
                "Filtered by category '%s': %d -> %d books remaining",
                args.category,
                original_count,
                len(books),
            )

        # 4. AI enrichment
        if not args.no_ai:
            enriched = 0
            for book in books:
                if book.description:
                    result = enrich_with_llm(book.description)
                    if result:
                        book.ai_genre = result.get("genre", "")
                        book.ai_mood = result.get("mood", "")
                        book.ai_audience = result.get("target_audience", "")
                        book.ai_themes = result.get("themes", [])
                        enriched += 1
                        if enriched % _LOG_EVERY == 0:
                            logger.info("AI-enriched %d books so far", enriched)
            logger.info("AI enrichment complete: %d books enriched", enriched)

        # 5. Export
        export_json(books, str(output_dir / "books.json"))
        export_csv(books, str(output_dir / "books.csv"))

    except GeminiApiKeyError as exc:
        logger.error("%s", exc)
        sys.exit(1)
    except Exception:
        logger.exception("Scraper failed")
        sys.exit(1)

    elapsed = time.perf_counter() - start
    rate = len(books) / elapsed if elapsed > 0 else 0.0
    logger.info(
        "Done. Books: %d | Elapsed: %.2fs | Rate: %.2f books/s",
        len(books),
        elapsed,
        rate,
    )


if __name__ == "__main__":
    main()
