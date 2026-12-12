from datetime import UTC, datetime
from unittest.mock import Mock

import pytest
from botocore.exceptions import ClientError, ReadTimeoutError

from app.content.s3_initializer import S3InitializationConflict
from app.news.s3_store import S3NewsStore
from app.news.state import Attempt, NewsState
from app.news.store import StateUnavailable
from app.videos.s3_store import S3VideoStore
from app.videos.state import SavedCategory, VideoAttempt, VideoBudget, VideoState
from app.videos.store import VideoStateUnavailable


@pytest.mark.parametrize(
    ("kind", "scenario"),
    [
        (kind, scenario)
        for kind in ("news", "videos")
        for scenario in ("success", "already_exists", "conflict", "timeout", "invalid")
    ]
    + [("videos", "missing_budget"), ("videos", "missing_quota_confirmation")],
)
def test_s3_store_initialization_preserves_state_and_rejects_unsafe_writes(
    kind, scenario
):
    now = datetime(2026, 12, 12, 12, tzinfo=UTC)
    client = Mock()
    key = f"{kind}/state.json"
    if kind == "news":
        state = NewsState(mode="live")
        state.providers["marketaux"].attempts.append(
            Attempt(
                id="existing-attempt",
                provider="marketaux",
                feed="overview",
                at=now,
                slot=now,
            )
        )
        store = S3NewsStore(client, "example-state", key)
        unavailable = StateUnavailable
        model = NewsState
        if scenario == "invalid":
            state.providers["marketaux"].attempts[0].provider = "currents"
    else:
        state = VideoState(
            mode="live",
            budget=VideoBudget(daily_quota=100, cost_per_search=1, request_budget=80),
            quota_confirmed_at=now,
            attempts=[
                VideoAttempt(id="existing-attempt", category="Finance", at=now, slot=now)
            ],
            categories={"Finance": SavedCategory(reservation_id="existing-attempt")},
        )
        store = S3VideoStore(client, "example-state", key)
        unavailable = VideoStateUnavailable
        model = VideoState
        if scenario == "invalid":
            state.budget.request_budget = 81
        elif scenario == "missing_budget":
            state.budget = None
        elif scenario == "missing_quota_confirmation":
            state.quota_confirmed_at = None

    original_error = None
    if scenario in ("already_exists", "conflict"):
        original_error = ClientError(
            {"Error": {
                "Code": "PreconditionFailed"
                if scenario == "already_exists"
                else "ConditionalRequestConflict",
            }},
            "PutObject",
        )
        client.put_object.side_effect = original_error
    elif scenario == "timeout":
        original_error = ReadTimeoutError(endpoint_url="https://example.com")
        client.put_object.side_effect = original_error

    before = state.model_dump_json()
    if scenario == "success":
        assert store.initialize(state) is None
    else:
        expected_error = (
            S3InitializationConflict
            if scenario in ("already_exists", "conflict")
            else unavailable
        )
        with pytest.raises(expected_error) as caught:
            store.initialize(state)
        assert caught.value.__cause__ is not None
        if scenario in ("already_exists", "conflict"):
            assert caught.value.__cause__ is original_error

    assert state.model_dump_json() == before
    client.get_object.assert_not_called()
    if scenario in ("invalid", "missing_budget", "missing_quota_confirmation"):
        client.put_object.assert_not_called()
    else:
        client.put_object.assert_called_once_with(
            Bucket="example-state",
            Key=key,
            Body=before.encode(),
            ContentType="application/json",
            IfNoneMatch="*",
        )
        assert model.model_validate_json(client.put_object.call_args.kwargs["Body"]) == state
