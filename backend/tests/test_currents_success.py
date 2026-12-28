import pytest

from app.news.providers import parse_articles


@pytest.mark.parametrize(
    "image", [None, "", "None", "null", "https://example.com/a.jpg"]
)
def test_currents_success(news_provider, currents_article, provider_response, image):
    currents_article["image"] = image
    news_provider.return_value = provider_response(
        {"status": "ok", "news": [currents_article]}
    )
    result = parse_articles("currents", {"status": "ok", "news": [currents_article]})
    assert result[0].provider == "currents"
    assert result[0].source == "publisher.example"
    assert bool(result[0].image_url) is (image == "https://example.com/a.jpg")
    news_provider.assert_not_called()
