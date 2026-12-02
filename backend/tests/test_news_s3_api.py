from datetime import UTC, datetime, timedelta
from io import BytesIO
from unittest.mock import Mock

from fastapi.testclient import TestClient

from app.main import app
from app.news.providers import NewsArticle
from app.news.routes import current_time
from app.news.state import NewsSnapshot, NewsState, StoredFeed


def test_news_api_reads_saved_s3_state(monkeypatch):
    now = datetime(2026, 12, 1, 12, tzinfo=UTC)

    article = NewsArticle(
        provider="marketaux",
        title="Example financial headline",
        url="https://example.com/news",
        source="example.com",
        published_at=now.isoformat(),
        image_url=None,
    )
    state = NewsState(
        mode="live",
        feeds={
            "marketaux:overview": StoredFeed(
                snapshot=NewsSnapshot(
                    articles=[article],
                    fetched_at=now,
                    fresh_until=now + timedelta(hours=6),
                    serve_until=now + timedelta(hours=24),
                )
            )
        },
    )

    payload = state.model_dump_json().encode()
    body = BytesIO(payload)
    s3_client = Mock()
    s3_client.get_object.return_value = {
        "Body": body,
        "ContentLength": len(payload),
    }

    monkeypatch.setenv("CONTENT_STATE_BACKEND", "s3")
    monkeypatch.setenv("CONTENT_STATE_BUCKET", "example-state")
    monkeypatch.setenv("NEWS_STATE_KEY", "news/state.json")
    monkeypatch.setenv("VIDEOS_STATE_KEY", "videos/state.json")
    monkeypatch.setattr(
        "app.content.stores.get_s3_client",
        Mock(return_value=s3_client),
    )
    monkeypatch.setitem(app.dependency_overrides, current_time, lambda: now)

    with TestClient(app) as client:
        response = client.get("/api/v1/news")

    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"

    data = response.json()
    assert len(data["articles"]) == 1
    assert data["articles"][0]["title"] == article.title
    assert data["demo"] is False
    assert data["preview"] is False
    assert data["stale"] is False

    s3_client.get_object.assert_called_once_with(
        Bucket="example-state",
        Key="news/state.json",
    )
    assert body.closed
