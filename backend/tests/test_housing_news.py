import asyncio

from app.news.govuk import FEED_URLS
from app.news.refresh import fetch_live


def test_housing_news(govuk_provider):
    result = asyncio.run(fetch_live("govuk", "housing"))
    assert len(result) == 1
    assert result[0].provider == "govuk"
    assert "Housing" in result[0].source
    request = govuk_provider.call_args.args[0]
    assert str(request.url) == FEED_URLS["housing"]
    assert "authorization" not in request.headers
