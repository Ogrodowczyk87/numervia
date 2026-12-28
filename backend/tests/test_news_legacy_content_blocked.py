from app.news.providers import NewsArticle


def test_live_api_never_serves_disabled_saved_content(news_client, saved_news, news_article):
    store, _, save = saved_news
    for provider in ["currents", "marketaux", "govuk"]:
        save(f"{provider}:overview", [NewsArticle(**{
            **news_article, "provider": provider, "url": f"https://example.com/{provider}"
        })])
    store.update(lambda state: setattr(state, "mode", "live"))
    before = store.path.read_bytes()
    response = news_client.get("/api/v1/news")
    assert response.status_code == 200
    assert [a["provider"] for a in response.json()["articles"]] == ["govuk"]
    assert store.path.read_bytes() == before
    store.update(lambda state: state.feeds.pop("govuk:overview"))
    assert news_client.get("/api/v1/news").status_code == 503
