import pytest

from app.news.providers import parse_articles


@pytest.mark.parametrize(
    "payload", [{}, {"data": None}, {"data": [{}]}, {"data": [{"title": "Incomplete"}]}]
)
def test_news_invalid_payload(news_provider, provider_response, payload):
    news_provider.return_value = provider_response(payload)
    with pytest.raises((ValueError, TypeError, KeyError)):
        parse_articles("marketaux", payload)
