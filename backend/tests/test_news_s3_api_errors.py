import json
from datetime import UTC, datetime, timedelta
from io import BytesIO
from unittest.mock import Mock

import pytest
from botocore.exceptions import ClientError, ReadTimeoutError
from fastapi.testclient import TestClient

from app.main import app
from app.news.routes import current_time
from app.news.state import NewsSnapshot, NewsState, StoredFeed


@pytest.mark.parametrize(
    "scenario",
    ["missing", "access_denied", "timeout", "invalid_json", "incomplete", "expired", "empty"],
)
def test_news_s3_failures_return_safe_503(monkeypatch, news_provider, scenario):
    now = datetime(2026, 12, 1, 12, tzinfo=UTC)
    state = NewsState(mode="live")
    if scenario == "expired":
        state.feeds["marketaux:overview"] = StoredFeed(
            snapshot=NewsSnapshot(
                articles=[],
                fetched_at=now - timedelta(hours=24),
                fresh_until=now - timedelta(hours=18),
                serve_until=now,
            )
        )
    payload = state.model_dump_json().encode()
    if scenario == "invalid_json":
        payload = b"invalid JSON"
    elif scenario == "incomplete":
        data = json.loads(payload)
        del data["providers"]["marketaux"]["attempts"]
        payload = json.dumps(data).encode()

    body = BytesIO(payload)
    s3_client = Mock()
    s3_client.get_object.return_value = {"Body": body, "ContentLength": len(payload)}
    if scenario in ("missing", "access_denied"):
        s3_client.get_object.side_effect = ClientError(
            {"Error": {
                "Code": "NoSuchKey" if scenario == "missing" else "AccessDenied",
                "Message": "Internal diagnostic text",
            }},
            "GetObject",
        )
    elif scenario == "timeout":
        s3_client.get_object.side_effect = ReadTimeoutError(
            endpoint_url="https://example.com/internal-state"
        )

    monkeypatch.setenv("CONTENT_STATE_BACKEND", "s3")
    monkeypatch.setenv("CONTENT_STATE_BUCKET", "example-state")
    monkeypatch.setenv("NEWS_STATE_KEY", "news/state.json")
    monkeypatch.setenv("VIDEOS_STATE_KEY", "videos/state.json")
    monkeypatch.setattr("app.content.stores.get_s3_client", Mock(return_value=s3_client))
    local_read = Mock(side_effect=AssertionError("Local fallback must not be read"))
    monkeypatch.setattr("app.news.store.FileNewsStore.read", local_read)
    monkeypatch.setitem(app.dependency_overrides, current_time, lambda: now)

    with TestClient(app) as client:
        response = client.get("/api/v1/news")

    assert response.status_code == 503
    assert response.headers["Cache-Control"] == "no-store"
    assert int(response.headers["Retry-After"]) > 0
    assert response.json() == {
        "detail": {
            "code": "news_unavailable",
            "message": "News is temporarily unavailable.",
        }
    }
    s3_client.get_object.assert_called_once_with(
        Bucket="example-state", Key="news/state.json"
    )
    local_read.assert_not_called()
    news_provider.assert_not_called()
    if scenario not in ("missing", "access_denied", "timeout"):
        assert body.closed
