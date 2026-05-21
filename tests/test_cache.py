"""Tests for src/cache.py — isolated via tmp_path to avoid touching .cache/llm.db."""

import pytest

import src.cache as cache_mod


@pytest.fixture(autouse=True)
def isolated_cache(tmp_path, monkeypatch):
    """Redirect _DB_DIR and _DB_PATH to a temp directory for full isolation."""
    db_dir = tmp_path / ".cache"
    monkeypatch.setattr(cache_mod, "_DB_DIR", db_dir)
    monkeypatch.setattr(cache_mod, "_DB_PATH", db_dir / "llm.db")


# ---------------------------------------------------------------------------
# _ensure_db
# ---------------------------------------------------------------------------


def test_ensure_db_creates_directory_and_table(tmp_path, monkeypatch):
    db_dir = tmp_path / ".cache"
    monkeypatch.setattr(cache_mod, "_DB_DIR", db_dir)
    monkeypatch.setattr(cache_mod, "_DB_PATH", db_dir / "llm.db")
    assert not db_dir.exists()
    conn = cache_mod._ensure_db()
    conn.close()
    assert db_dir.exists()
    assert (db_dir / "llm.db").exists()


# ---------------------------------------------------------------------------
# set / get roundtrip
# ---------------------------------------------------------------------------


def test_set_and_get_roundtrip():
    cache_mod.set("key1", {"genre": "fiction", "mood": "dark"})
    result = cache_mod.get("key1")
    assert result == {"genre": "fiction", "mood": "dark"}


def test_get_missing_key_returns_none():
    assert cache_mod.get("nonexistent-key-xyz") is None


def test_set_overwrites_existing_key():
    cache_mod.set("dup", {"v": 1})
    cache_mod.set("dup", {"v": 2})
    assert cache_mod.get("dup") == {"v": 2}


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


def test_get_handles_unicode_values():
    payload = {"description": "Crème Brûlée — açúcar e canela"}
    cache_mod.set("unicode-key", payload)
    assert cache_mod.get("unicode-key") == payload


def test_set_creates_cache_file(tmp_path, monkeypatch):
    db_dir = tmp_path / ".cache"
    monkeypatch.setattr(cache_mod, "_DB_DIR", db_dir)
    monkeypatch.setattr(cache_mod, "_DB_PATH", db_dir / "llm.db")
    assert not (db_dir / "llm.db").exists()
    cache_mod.set("k", {"a": 1})
    assert (db_dir / "llm.db").exists()


def test_multiple_keys_independent():
    cache_mod.set("alpha", {"x": 1})
    cache_mod.set("beta", {"x": 2})
    assert cache_mod.get("alpha") == {"x": 1}
    assert cache_mod.get("beta") == {"x": 2}


# ---------------------------------------------------------------------------
# _hash
# ---------------------------------------------------------------------------


def test_hash_is_deterministic():
    h1 = cache_mod._hash("test description")
    h2 = cache_mod._hash("test description")
    assert h1 == h2


def test_hash_length_is_64():
    assert len(cache_mod._hash("anything")) == 64  # SHA-256 hex digest


def test_hash_different_inputs_differ():
    assert cache_mod._hash("abc") != cache_mod._hash("xyz")
