import asyncio
from datetime import UTC, datetime
from unittest.mock import AsyncMock, Mock

import pytest

from app.news.providers import request_news
from app.news.refresh import fetch_live, refresh_feed


@pytest.mark.parametrize("provider", ["currents", "marketaux"])
@pytest.mark.parametrize("feed", ["overview", "housing"])
def test_disabled_live_sources_cannot_fetch_or_reserve(monkeypatch, provider, feed):
    network = Mock(side_effect=AssertionError("No HTTP client may be created"))
    monkeypatch.setattr("app.news.refresh.httpx.AsyncClient", network)
    with pytest.raises(ValueError, match="disabled"):
        asyncio.run(fetch_live(provider, feed, "unused-private-value"))
    client = Mock()
    with pytest.raises(ValueError, match="disabled"):
        asyncio.run(request_news(client, provider, "unused-private-value", feed))
    client.get.assert_not_called()
    if not (provider == "marketaux" and feed == "housing"):
        store, fetch = Mock(), AsyncMock()
        now = datetime(2026, 12, 28, 12, tzinfo=UTC)
        with pytest.raises(ValueError, match="disabled"):
            asyncio.run(refresh_feed(store, f"{provider}:{feed}", now, now, fetch, mode="live"))
        store.update.assert_not_called()
        fetch.assert_not_awaited()
    network.assert_not_called()
