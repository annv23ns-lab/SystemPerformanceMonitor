from unittest.mock import patch

from core.cache import DataCache


def test_new_cache_is_expired():

    cache = DataCache(ttl=5)

    assert cache.is_expired() is True


def test_cache_set_and_get():

    cache = DataCache(ttl=5)

    cache.set({"value": 100})

    assert cache.get() == {"value": 100}


def test_cache_not_expired():

    cache = DataCache(ttl=5)

    with patch(
        "core.cache.time.monotonic",
        return_value=100
    ):
        cache.set("data")

    with patch(
        "core.cache.time.monotonic",
        return_value=103
    ):
        assert cache.is_expired() is False


def test_cache_expired():

    cache = DataCache(ttl=5)

    with patch(
        "core.cache.time.monotonic",
        return_value=100
    ):
        cache.set("data")

    with patch(
        "core.cache.time.monotonic",
        return_value=106
    ):
        assert cache.is_expired() is True


def test_cache_reuses_data():

    cache = DataCache(ttl=5)

    calls = []

    def fetch_data():
        calls.append(1)
        return "new data"

    first = cache.get_or_update(fetch_data)
    second = cache.get_or_update(fetch_data)

    assert first == second
    assert len(calls) == 1


def test_cache_clear():

    cache = DataCache(ttl=5)

    cache.set("data")
    cache.clear()

    assert cache.get() is None
    assert cache.is_expired() is True
