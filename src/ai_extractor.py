import json
import logging
import os
import re
import time

import requests

from src.cache import _hash
from src.cache import get as cache_get
from src.cache import set as cache_set

logger = logging.getLogger(__name__)

DEFAULT_GEMINI_MODEL = "gemini-2.5-flash-lite"
GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
GEMINI_MODEL_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}"
REQUEST_TIMEOUT_SECONDS = 30
_ERROR_BODY_MAX_LEN = 500
_MAX_429_RETRIES = 6
_RETRY_AFTER_CAP_SECONDS = 120.0
_FALLBACK_HTTP_STATUSES = frozenset({400, 404})
_INVALID_KEY_MARKERS = ("api key not valid", "invalid api key")


class GeminiApiKeyError(Exception):
    """Raised when GEMINI_API_KEY is present but rejected by the Gemini API."""


def validate_gemini_api_key() -> bool:
    """Validate GEMINI_API_KEY via a lightweight models GET.

    Returns False if the key is missing or blank (no HTTP call).
    Returns True and logs success if the key is accepted.
    Raises GeminiApiKeyError on auth failure or unreachable API.
    """
    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not api_key:
        return False

    model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
    url = GEMINI_MODEL_URL.format(model=model)
    try:
        response = requests.get(
            url,
            headers={"x-goog-api-key": api_key},
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
    except requests.HTTPError as exc:
        body = _error_body(exc).lower()
        status = _http_status(exc)
        if status in (401, 403) or any(m in body for m in _INVALID_KEY_MARKERS):
            raise GeminiApiKeyError(
                "GEMINI_API_KEY inválida ou sem permissão — verifique a chave no .env"
            ) from exc
        raise GeminiApiKeyError(
            f"Falha ao validar GEMINI_API_KEY (HTTP {status}): {_error_body(exc)}"
        ) from exc
    except requests.RequestException as exc:
        raise GeminiApiKeyError(
            f"Não foi possível validar GEMINI_API_KEY: {exc}"
        ) from exc

    logger.info("GEMINI_API_KEY validada com sucesso")
    return True


SYSTEM = (
    "Você é um analisador literário. Receba uma descrição de livro e retorne "
    "APENAS JSON válido com: genre, mood, target_audience e themes. "
    "Use strings curtas e no máximo 3 temas. Sem markdown, sem texto fora do JSON."
)

_RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "genre": {"type": "string", "description": "Gênero literário curto."},
        "mood": {"type": "string", "description": "Tom ou atmosfera principal."},
        "target_audience": {"type": "string", "description": "Público-alvo provável."},
        "themes": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Até 3 temas principais.",
        },
    },
    "required": ["genre", "mood", "target_audience", "themes"],
}


def _gemini_request_delay() -> float:
    raw = os.getenv("GEMINI_REQUEST_DELAY_SECONDS", "0")
    try:
        return max(0.0, float(raw))
    except ValueError:
        return 0.0


_last_request_at: float = 0.0


def _build_payload(description: str, *, structured: bool = True) -> dict:
    prompt = f"{SYSTEM}\n\nDescrição do livro:\n{description}"
    generation_config: dict = {
        "temperature": 0.2,
        "maxOutputTokens": 300,
    }
    if structured:
        generation_config["responseMimeType"] = "application/json"
        generation_config["responseSchema"] = _RESPONSE_SCHEMA
    return {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": generation_config,
    }


def _extract_text(response_json: dict) -> str:
    return response_json["candidates"][0]["content"]["parts"][0]["text"].strip()


def _error_body(exc: requests.HTTPError) -> str:
    if exc.response is None:
        return ""
    return (exc.response.text or "")[:_ERROR_BODY_MAX_LEN]


def _http_status(exc: requests.HTTPError) -> int | None:
    if exc.response is None:
        return None
    return exc.response.status_code


def _retry_after_seconds(exc: requests.HTTPError) -> float:
    if exc.response is not None:
        retry_after = exc.response.headers.get("Retry-After")
        if retry_after:
            try:
                return min(float(retry_after), _RETRY_AFTER_CAP_SECONDS)
            except ValueError:
                pass
    match = re.search(r"retry in ([\d.]+)s", _error_body(exc), re.IGNORECASE)
    if match:
        return min(float(match.group(1)) + 0.5, _RETRY_AFTER_CAP_SECONDS)
    return 2.0


def _throttle_before_request() -> None:
    global _last_request_at
    delay = _gemini_request_delay()
    if delay <= 0:
        return
    if _last_request_at:
        elapsed = time.monotonic() - _last_request_at
        if elapsed < delay:
            time.sleep(delay - elapsed)


def _mark_request_sent() -> None:
    global _last_request_at
    _last_request_at = time.monotonic()


def _call_gemini(api_key: str, model: str, payload: dict) -> dict:
    _throttle_before_request()
    response = requests.post(
        GEMINI_API_URL.format(model=model),
        headers={
            "x-goog-api-key": api_key,
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    _mark_request_sent()
    response.raise_for_status()
    return response.json()


def _call_gemini_with_retry(api_key: str, model: str, payload: dict) -> dict:
    last_exc: requests.HTTPError | None = None
    for attempt in range(_MAX_429_RETRIES):
        try:
            return _call_gemini(api_key, model, payload)
        except requests.HTTPError as exc:
            last_exc = exc
            if _http_status(exc) == 429 and attempt < _MAX_429_RETRIES - 1:
                wait = _retry_after_seconds(exc)
                logger.warning(
                    "Gemini rate limit (tentativa %d/%d), aguardando %.1fs",
                    attempt + 1,
                    _MAX_429_RETRIES,
                    wait,
                )
                time.sleep(wait)
                continue
            raise
    if last_exc is not None:
        raise last_exc
    raise RuntimeError("_call_gemini_with_retry ended without response or exception")


def _parse_response(response_json: dict) -> dict:
    return json.loads(_extract_text(response_json))


def _store_parsed_result(
    cache_key: str, response_json: dict, *, prompt_only: bool = False
) -> dict:
    try:
        result = _parse_response(response_json)
        cache_set(cache_key, result)
        if prompt_only:
            logger.warning(
                "Enriquecimento AI concluído sem responseSchema (modo prompt-only)"
            )
        return result
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        logger.warning("Falha ao parsear resposta Gemini: %s", exc)
        return {}


def enrich_with_llm(description: str) -> dict:
    if not description or not description.strip():
        return {}

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        logger.warning("GEMINI_API_KEY ausente — pulando enriquecimento AI")
        return {}

    model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
    key = _hash(f"gemini:{model}:{description}")
    cached = cache_get(key)
    if cached is not None:
        logger.info("Cache HIT para hash %s", key[:8])
        return cached

    try:
        response_json = _call_gemini_with_retry(
            api_key, model, _build_payload(description, structured=True)
        )
        return _store_parsed_result(key, response_json)
    except requests.HTTPError as exc:
        status = _http_status(exc)
        logger.warning(
            "Falha no enriquecimento AI via Gemini (structured): %s — %s",
            exc,
            _error_body(exc),
        )
        if status == 429:
            logger.warning(
                "Cota/rate limit Gemini esgotada após %d tentativas — livro sem AI",
                _MAX_429_RETRIES,
            )
            return {}
        if status not in _FALLBACK_HTTP_STATUSES:
            return {}
        try:
            response_json = _call_gemini_with_retry(
                api_key, model, _build_payload(description, structured=False)
            )
            return _store_parsed_result(key, response_json, prompt_only=True)
        except requests.HTTPError as fallback_exc:
            if _http_status(fallback_exc) == 429:
                logger.warning(
                    "Cota/rate limit Gemini no fallback — livro sem AI: %s",
                    _error_body(fallback_exc)[:200],
                )
            else:
                logger.warning(
                    "Falha no enriquecimento AI via Gemini: %s — %s",
                    fallback_exc,
                    _error_body(fallback_exc),
                )
            return {}
    except requests.RequestException as exc:
        logger.warning("Falha no enriquecimento AI via Gemini: %s", exc)
        return {}
