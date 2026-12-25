"""Video API reads saved S3 metadata without contacting YouTube."""

from datetime import UTC, datetime, timedelta
from io import BytesIO
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.videos.routes import current_time
from app.videos.state import (
    CATEGORIES,
    SavedCategory,
    Video,
    VideoBudget,
    VideoSnapshot,
    VideoState,
)


@pytest.mark.parametrize("complete", [True, False])
def test_videos_api_reads_saved_s3_state(monkeypatch, video_provider, complete):
    now = datetime(2026, 12, 25, 12, tzinfo=UTC)
    categories = CATEGORIES if complete else ("Finance",)
    videos = [
        Video(
            video_id=f"example000{index}",
            title=f"Example {category} video",
            channel="Example channel",
            thumbnail_url="https://example.com/thumbnail.jpg",
            published_at=now,
            category=category,
        )
        for index, category in enumerate(categories)
    ]
    state = VideoState(
        mode="live",
        budget=VideoBudget(daily_quota=100, cost_per_search=1, request_budget=80),
        quota_confirmed_at=now,
        categories={
            video.category: SavedCategory(
                snapshot=VideoSnapshot(
                    videos=[video],
                    updated_at=now,
                    fresh_until=now + timedelta(hours=6),
                    serve_until=now + timedelta(hours=24),
                )
            )
            for video in videos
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
        "app.content.stores.get_s3_client", Mock(return_value=s3_client)
    )
    monkeypatch.setitem(app.dependency_overrides, current_time, lambda: now)
    local_read = Mock(side_effect=AssertionError("Local fallback must not be read"))
    monkeypatch.setattr("app.videos.store.FileVideoStore.read", local_read)

    with TestClient(app) as client:
        response = client.get("/api/v1/videos")

    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    data = response.json()
    assert data["videos"] == [video.model_dump(mode="json") for video in videos]
    assert data["demo"] is False
    assert data["stale"] is (not complete)
    assert datetime.fromisoformat(data["updated_at"]) == now
    assert datetime.fromisoformat(data["fresh_until"]) == now + timedelta(hours=6)
    assert datetime.fromisoformat(data["serve_until"]) == now + timedelta(hours=24)
    s3_client.get_object.assert_called_once_with(
        Bucket="example-state", Key="videos/state.json"
    )
    s3_client.put_object.assert_not_called()
    local_read.assert_not_called()
    video_provider.assert_not_called()
    assert body.closed
