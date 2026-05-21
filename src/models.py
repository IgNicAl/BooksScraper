from dataclasses import asdict, dataclass, field


@dataclass
class Book:
    title: str
    price_gbp: float
    rating: int
    availability: str
    thumbnail_url: str
    detail_url: str
    scraped_at: str  # ISO-8601 UTC
    description: str = ""
    upc: str = ""
    tax_gbp: float = 0.0
    num_reviews: int = 0
    category: str = ""
    ai_genre: str = ""
    ai_mood: str = ""
    ai_audience: str = ""
    ai_themes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)
