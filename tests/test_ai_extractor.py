"""Tests for src/ai_extractor.py — Anthropic client is fully mocked."""

import json
from unittest.mock import MagicMock, patch

from src.ai_extractor import enrich_with_llm

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_VALID_RESPONSE = {
    "genre": "Fiction",
    "mood": "Adventurous",
    "target_audience": "Young Adults",
    "themes": ["courage", "friendship", "discovery"],
}


def _make_mock_msg(text: str) -> MagicMock:
    msg = MagicMock()
    msg.content[0].text = text
    return msg


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_enrich_returns_empty_when_no_api_key(monkeypatch):
    """Missing ANTHROPIC_API_KEY → empty dict, no API call."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    result = enrich_with_llm("Some interesting book description.")
    assert result == {}


def test_enrich_returns_empty_when_description_empty(monkeypatch):
    """Empty or whitespace-only description → empty dict immediately."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    assert enrich_with_llm("") == {}
    assert enrich_with_llm("   ") == {}


def test_enrich_calls_api_and_returns_parsed_dict(monkeypatch):
    """Cache miss → Anthropic called → valid JSON returned and cached."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")

    with (
        patch("src.ai_extractor.cache_get", return_value=None),
        patch("src.ai_extractor.cache_set") as mock_cache_set,
        patch("src.ai_extractor.Anthropic") as mock_anthropic,
    ):
        mock_anthropic.return_value.messages.create.return_value = _make_mock_msg(
            json.dumps(_VALID_RESPONSE)
        )
        result = enrich_with_llm("A great adventure story about young heroes.")

    assert result == _VALID_RESPONSE
    mock_cache_set.assert_called_once()


def test_enrich_uses_cache_on_second_call(monkeypatch):
    """Second call with same description hits cache; API called only once."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")

    with (
        patch("src.ai_extractor.cache_get") as mock_cache_get,
        patch("src.ai_extractor.cache_set"),
        patch("src.ai_extractor.Anthropic") as mock_anthropic,
    ):
        mock_anthropic.return_value.messages.create.return_value = _make_mock_msg(
            json.dumps(_VALID_RESPONSE)
        )

        # First call: cache miss → hits API
        mock_cache_get.return_value = None
        result1 = enrich_with_llm("A detective novel set in London.")
        assert result1 == _VALID_RESPONSE

        # Second call: cache hit → skips API
        mock_cache_get.return_value = _VALID_RESPONSE
        result2 = enrich_with_llm("A detective novel set in London.")
        assert result2 == _VALID_RESPONSE

        # API must have been called exactly once across both calls
        assert mock_anthropic.return_value.messages.create.call_count == 1


def test_enrich_returns_empty_on_invalid_json(monkeypatch):
    """API returns non-JSON text → graceful fallback to empty dict."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")

    with (
        patch("src.ai_extractor.cache_get", return_value=None),
        patch("src.ai_extractor.cache_set"),
        patch("src.ai_extractor.Anthropic") as mock_anthropic,
    ):
        mock_anthropic.return_value.messages.create.return_value = _make_mock_msg(
            "This is definitely not valid JSON!"
        )
        result = enrich_with_llm("A mystery novel with a twist ending.")

    assert result == {}
