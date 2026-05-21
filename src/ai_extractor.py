import json
import logging
import os

from anthropic import Anthropic

from src.cache import _hash
from src.cache import get as cache_get
from src.cache import set as cache_set

logger = logging.getLogger(__name__)

SYSTEM = (
    "Você é um analisador literário. Receba uma descrição de livro e retorne"
    " APENAS JSON válido com:\n"
    '{"genre": "string curta", "mood": "string curta", "target_audience": "string curta",'
    ' "themes": ["tema1", "tema2", "tema3"]}\n'
    "Sem markdown, sem texto fora do JSON."
)


def enrich_with_llm(description: str) -> dict:
    if not description or not description.strip():
        return {}
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        logger.warning("ANTHROPIC_API_KEY ausente — pulando enriquecimento AI")
        return {}
    key = _hash(description)
    cached = cache_get(key)
    if cached is not None:
        logger.info(f"Cache HIT para hash {key[:8]}")
        return cached
    try:
        client = Anthropic(api_key=api_key)
        msg = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=300,
            system=SYSTEM,
            messages=[{"role": "user", "content": description}],
        )
        text = msg.content[0].text.strip()
        result = json.loads(text)
        cache_set(key, result)
        return result
    except Exception as e:
        logger.warning(f"Falha no enriquecimento AI: {e}")
        return {}
