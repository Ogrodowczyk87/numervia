import asyncio

import pytest

from app.news.govuk import FEED_URLS, SOURCES
from app.news.refresh import fetch_live


@pytest.mark.parametrize("feed", ["overview", "housing"])
def test_govuk_fetch_uses_fixed_public_feed_without_credentials(govuk_provider, feed):
    articles = asyncio.run(fetch_live("govuk", feed, "unused-private-value"))
    request = govuk_provider.call_args.args[0]
    assert str(request.url) == FEED_URLS[feed]
    assert "authorization" not in request.headers
    assert not request.url.query
    assert articles[0].source == SOURCES[feed]
    assert articles[0].provider == "govuk"
    assert articles[0].image_url is None
    assert "summary" not in articles[0].model_dump()
