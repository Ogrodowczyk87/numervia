"""S3 failures produce safe API errors without a provider or local fallback."""

import json
from datetime import UTC, datetime, timedelta
from io import BytesIO
from unittest.mock import Mock

import pytest
from botocore.exceptions import ClientError, ReadTimeoutError
from fastapi.testclient import TestClient

from app.main import app
from app.videos.routes import current_time
from app.videos.state import SavedCategory, VideoSnapshot, VideoState


@pytest.mark.parametrize(
    "scenario",
    [
        "missing", "access_denied", "timeout", "invalid_json",
        "incomplete", "expired", "empty",
    ],
)
def test_videos_s3_failures_return_safe_503(monkeypatch, video_provider, scenario):
    now = datetime(2026, 12, 25, 12, tzinfo=UTC)
    state = VideoState(mode="live")
    if scenario == "expired":
        state.categories["Finance"] = SavedCategory(
            snapshot=VideoSnapshot(
                videos=[],
                updated_at=now - timedelta(hours=24),
                fresh_until=now - timedelta(hours=18),
                serve_until=now,
            )
        )
    payload = state.model_dump_json().encode()
    if scenario == "invalid_json":
        payload = b"invalid JSON"
    elif scenario == "incomplete":
        data = json.loads(payload)
        del data["attempts"]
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
    monkeypatch.setattr("app.videos.store.FileVideoStore.read", local_read)
    monkeypatch.setitem(app.dependency_overrides, current_time, lambda: now)

    with TestClient(app) as client:
        response = client.get("/api/v1/videos")

    assert response.status_code == 503
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["Retry-After"] == "21600"
    assert response.json() == {
        "detail": {
            "code": "videos_unavailable",
            "message": "Videos are temporarily unavailable.",
        }
    }
    s3_client.get_object.assert_called_once_with(
        Bucket="example-state", Key="videos/state.json"
    )
    s3_client.put_object.assert_not_called()
    local_read.assert_not_called()
    video_provider.assert_not_called()
    if scenario not in ("missing", "access_denied", "timeout"):
        assert body.closed
