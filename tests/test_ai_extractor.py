"""Tests for src/ai_extractor.py — Gemini HTTP calls are fully mocked."""

import json
from unittest.mock import MagicMock, patch

import pytest
import requests

import logging

from src.ai_extractor import (
    DEFAULT_GEMINI_MODEL,
    GeminiApiKeyError,
    enrich_with_llm,
    validate_gemini_api_key,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_VALID_RESPONSE = {
    "genre": "Fiction",
    "mood": "Adventurous",
    "target_audience": "Young Adults",
    "themes": ["courage", "friendship", "discovery"],
}


def _make_mock_response(text: str) -> MagicMock:
    response = MagicMock()
    response.json.return_value = {
        "candidates": [{"content": {"parts": [{"text": text}]}}]
    }
    return response


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_enrich_returns_empty_when_no_api_key(monkeypatch):
    """Missing GEMINI_API_KEY → empty dict, no API call."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    result = enrich_with_llm("Some interesting book description.")
    assert result == {}


def test_enrich_returns_empty_when_description_empty(monkeypatch):
    """Empty or whitespace-only description → empty dict immediately."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    assert enrich_with_llm("") == {}
    assert enrich_with_llm("   ") == {}


def test_enrich_calls_api_and_returns_parsed_dict(monkeypatch):
    """Cache miss → Gemini called → valid JSON returned and cached."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.delenv("GEMINI_MODEL", raising=False)

    with (
        patch("src.ai_extractor.cache_get", return_value=None),
        patch("src.ai_extractor.cache_set") as mock_cache_set,
        patch("src.ai_extractor.requests.post") as mock_post,
    ):
        mock_post.return_value = _make_mock_response(json.dumps(_VALID_RESPONSE))
        result = enrich_with_llm("A great adventure story about young heroes.")

    assert result == _VALID_RESPONSE
    mock_cache_set.assert_called_once()
    mock_post.assert_called_once()

    url = mock_post.call_args.args[0]
    kwargs = mock_post.call_args.kwargs
    assert DEFAULT_GEMINI_MODEL in url
    assert kwargs["headers"]["x-goog-api-key"] == "test-key"
    generation_config = kwargs["json"]["generationConfig"]
    assert generation_config["responseMimeType"] == "application/json"
    assert generation_config["responseSchema"]["required"] == [
        "genre",
        "mood",
        "target_audience",
        "themes",
    ]


def test_enrich_uses_cache_on_second_call(monkeypatch):
    """Second call with same description hits cache; API called only once."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    with (
        patch("src.ai_extractor.cache_get") as mock_cache_get,
        patch("src.ai_extractor.cache_set"),
        patch("src.ai_extractor.requests.post") as mock_post,
    ):
        mock_post.return_value = _make_mock_response(json.dumps(_VALID_RESPONSE))

        # First call: cache miss → hits API
        mock_cache_get.return_value = None
        result1 = enrich_with_llm("A detective novel set in London.")
        assert result1 == _VALID_RESPONSE

        # Second call: cache hit → skips API
        mock_cache_get.return_value = _VALID_RESPONSE
        result2 = enrich_with_llm("A detective novel set in London.")
        assert result2 == _VALID_RESPONSE

        assert mock_post.call_count == 1


def test_enrich_returns_empty_on_invalid_json(monkeypatch):
    """API returns non-JSON text → graceful fallback to empty dict."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    with (
        patch("src.ai_extractor.cache_get", return_value=None),
        patch("src.ai_extractor.cache_set"),
        patch("src.ai_extractor.requests.post") as mock_post,
    ):
        mock_post.return_value = _make_mock_response("This is definitely not valid JSON!")
        result = enrich_with_llm("A mystery novel with a twist ending.")

    assert result == {}


def test_enrich_returns_empty_on_http_error(monkeypatch):
    """Gemini HTTP errors are handled without crashing the pipeline."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    with (
        patch("src.ai_extractor.cache_get", return_value=None),
        patch("src.ai_extractor.cache_set"),
        patch("src.ai_extractor.requests.post") as mock_post,
    ):
        mock_post.return_value.raise_for_status.side_effect = requests.HTTPError("boom")
        result = enrich_with_llm("A mystery novel with a twist ending.")

    assert result == {}


def _http_error(status: int, body: str = "") -> requests.HTTPError:
    response = MagicMock()
    response.status_code = status
    response.text = body
    response.headers = {}
    exc = requests.HTTPError(f"{status} error")
    exc.response = response
    return exc


def test_enrich_retries_on_429_then_succeeds(monkeypatch):
    """429 is retried; pipeline does not crash and eventually parses JSON."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_REQUEST_DELAY_SECONDS", "0")

    ok_response = _make_mock_response(json.dumps(_VALID_RESPONSE))
    rate_limited = MagicMock()
    rate_limited.raise_for_status.side_effect = _http_error(
        429, '{"error":{"message":"Please retry in 0.01s"}}'
    )

    with (
        patch("src.ai_extractor.cache_get", return_value=None),
        patch("src.ai_extractor.cache_set"),
        patch("src.ai_extractor.time.sleep"),
        patch("src.ai_extractor.requests.post") as mock_post,
    ):
        mock_post.side_effect = [rate_limited, ok_response]
        result = enrich_with_llm("A mystery novel with a twist ending.")

    assert result == _VALID_RESPONSE
    assert mock_post.call_count == 2


def test_enrich_no_fallback_on_429(monkeypatch):
    """429 after retries does not trigger a second prompt-only API call."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_REQUEST_DELAY_SECONDS", "0")

    always_429 = MagicMock()
    always_429.raise_for_status.side_effect = _http_error(429, "quota")

    with (
        patch("src.ai_extractor.cache_get", return_value=None),
        patch("src.ai_extractor.cache_set"),
        patch("src.ai_extractor.time.sleep"),
        patch("src.ai_extractor.requests.post") as mock_post,
    ):
        mock_post.return_value = always_429
        result = enrich_with_llm("A mystery novel with a twist ending.")

    assert result == {}
    assert mock_post.call_count == 6


def test_enrich_fallback_invalid_json_returns_empty(monkeypatch):
    """400 → fallback succeeds HTTP-wise but bad JSON still returns {} without crash."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_REQUEST_DELAY_SECONDS", "0")

    bad_request = MagicMock()
    bad_request.raise_for_status.side_effect = _http_error(400, "invalid schema")
    bad_json = _make_mock_response("not json")

    with (
        patch("src.ai_extractor.cache_get", return_value=None),
        patch("src.ai_extractor.cache_set"),
        patch("src.ai_extractor.requests.post") as mock_post,
    ):
        mock_post.side_effect = [bad_request, bad_json]
        result = enrich_with_llm("A mystery novel with a twist ending.")

    assert result == {}
    assert mock_post.call_count == 2


# ---------------------------------------------------------------------------
# validate_gemini_api_key
# ---------------------------------------------------------------------------


def test_validate_returns_false_when_no_key(monkeypatch):
    """Missing GEMINI_API_KEY → False, no HTTP call."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with patch("src.ai_extractor.requests.get") as mock_get:
        assert validate_gemini_api_key() is False
    mock_get.assert_not_called()


def test_validate_success_logs_and_returns_true(monkeypatch, caplog):
    """Present key + HTTP 200 → True and success log."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    mock_response = MagicMock()
    with patch("src.ai_extractor.requests.get", return_value=mock_response) as mock_get:
        with caplog.at_level(logging.INFO, logger="src.ai_extractor"):
            assert validate_gemini_api_key() is True
    mock_get.assert_called_once()
    url = mock_get.call_args.args[0]
    assert DEFAULT_GEMINI_MODEL in url
    assert mock_get.call_args.kwargs["headers"]["x-goog-api-key"] == "test-key"
    assert "GEMINI_API_KEY validada com sucesso" in caplog.text


def test_validate_invalid_key_raises(monkeypatch):
    """403 with invalid key body → GeminiApiKeyError."""
    monkeypatch.setenv("GEMINI_API_KEY", "bad-key")
    mock_response = MagicMock()
    mock_response.raise_for_status.side_effect = _http_error(403, "API key not valid")
    with patch("src.ai_extractor.requests.get", return_value=mock_response):
        with pytest.raises(GeminiApiKeyError, match="inválida"):
            validate_gemini_api_key()
