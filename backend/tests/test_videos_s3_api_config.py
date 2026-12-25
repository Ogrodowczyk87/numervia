"""Invalid storage configuration never falls back or contacts YouTube."""

from unittest.mock import Mock

import pytest
from botocore.exceptions import NoCredentialsError
from fastapi.testclient import TestClient

from app.main import app


@pytest.mark.parametrize(
    "scenario",
    [
        "invalid_backend", "CONTENT_STATE_BUCKET", "NEWS_STATE_KEY",
        "VIDEOS_STATE_KEY", "blank_bucket", "client_error",
    ],
)
def test_videos_storage_configuration_errors_return_safe_503(
    monkeypatch, video_provider, scenario
):
    monkeypatch.setenv("CONTENT_STATE_BACKEND", "s3")
    monkeypatch.setenv("CONTENT_STATE_BUCKET", "example-state")
    monkeypatch.setenv("NEWS_STATE_KEY", "news/state.json")
    monkeypatch.setenv("VIDEOS_STATE_KEY", "videos/state.json")
    create_client = Mock(side_effect=AssertionError("Client must not be created"))
    if scenario == "invalid_backend":
        monkeypatch.setenv("CONTENT_STATE_BACKEND", "invalid")
    elif scenario == "blank_bucket":
        monkeypatch.setenv("CONTENT_STATE_BUCKET", "   ")
    elif scenario == "client_error":
        create_client.side_effect = NoCredentialsError()
    else:
        monkeypatch.delenv(scenario)

    monkeypatch.setattr("app.content.stores.get_s3_client", create_client)
    local_read = Mock(side_effect=AssertionError("Local fallback must not be read"))
    monkeypatch.setattr("app.videos.store.FileVideoStore.read", local_read)

    with TestClient(app) as client:
        response = client.get("/api/v1/videos")

    assert response.status_code == 503
    assert response.headers["Cache-Control"] == "no-store"
    assert response.json() == {
        "detail": {
            "code": "videos_unavailable",
            "message": "Videos are temporarily unavailable.",
        }
    }
    if scenario == "client_error":
        create_client.assert_called_once_with()
    else:
        create_client.assert_not_called()
    local_read.assert_not_called()
    video_provider.assert_not_called()
