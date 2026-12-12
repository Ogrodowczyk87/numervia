import asyncio
from datetime import UTC, datetime
from io import BytesIO
from unittest.mock import AsyncMock, Mock

import pytest
from botocore.exceptions import ClientError, ReadTimeoutError

from app.videos.refresh import refresh_category
from app.videos.s3_store import S3VideoStore
from app.videos.state import SavedCategory, Video, VideoAttempt, VideoBudget, VideoState
from app.videos.store import VideoStateUnavailable


@pytest.mark.parametrize(
    "scenario",
    [
        "success",
        "reservation_timeout",
        "reservation_timeout_after_commit",
        "result_conflict",
        "result_timeout",
    ],
)
def test_video_s3_refresh_requires_committed_reservation(scenario):
    now = datetime(2026, 12, 12, 12, tzinfo=UTC)
    budget = VideoBudget(daily_quota=100, cost_per_search=1, request_budget=80)
    initial = VideoState(mode="live", budget=budget, quota_confirmed_at=now)
    storage = {"payload": initial.model_dump_json().encode(), "version": 0}
    bodies = []
    events = []
    video = Video(
        video_id="example0001",
        title="Example financial video",
        channel="Example channel",
        thumbnail_url="https://example.com/thumbnail.jpg",
        published_at=now,
        category="Finance",
    )

    def get_object(**kwargs):
        assert kwargs == {"Bucket": "example-state", "Key": "videos/state.json"}
        body = BytesIO(storage["payload"])
        bodies.append(body)
        events.append("read")
        return {
            "Body": body,
            "ContentLength": len(storage["payload"]),
            "ETag": f'"version-{storage["version"]}"',
        }

    def put_object(**kwargs):
        assert kwargs["Bucket"] == "example-state"
        assert kwargs["Key"] == "videos/state.json"
        assert kwargs["IfMatch"] == f'"version-{storage["version"]}"'
        state = VideoState.model_validate_json(kwargs["Body"])
        is_result = state.categories["Finance"].snapshot is not None
        if not is_result and scenario == "reservation_timeout":
            events.append("reservation_timeout")
            raise ReadTimeoutError(endpoint_url="https://example.com")
        if is_result and scenario == "result_timeout":
            events.append("result_timeout")
            raise ReadTimeoutError(endpoint_url="https://example.com")
        if is_result and scenario == "result_conflict" and "conflict" not in events:
            concurrent = VideoState.model_validate_json(storage["payload"])
            concurrent.attempts.append(
                VideoAttempt(id="other-process", category="Economy", at=now, slot=now)
            )
            concurrent.categories["Economy"] = SavedCategory(reservation_id="other-process")
            storage["payload"] = concurrent.model_dump_json().encode()
            storage["version"] += 1
            events.append("conflict")
            raise ClientError({"Error": {"Code": "PreconditionFailed"}}, "PutObject")

        storage["payload"] = kwargs["Body"]
        storage["version"] += 1
        events.append("result_saved" if is_result else "reservation_saved")
        if not is_result and scenario == "reservation_timeout_after_commit":
            raise ReadTimeoutError(endpoint_url="https://example.com")
        return {}

    async def fetch(category):
        assert category == "Finance"
        committed = VideoState.model_validate_json(storage["payload"])
        attempts = committed.attempts
        assert len(attempts) == 1
        record = committed.categories["Finance"]
        assert record.reservation_id == attempts[0].id
        assert record.snapshot is None
        assert events[-1] == "reservation_saved"
        events.append("fetch")
        return [video]

    client = Mock()
    client.get_object.side_effect = get_object
    client.put_object.side_effect = put_object
    fetcher = AsyncMock(side_effect=fetch)
    store = S3VideoStore(client, "example-state", "videos/state.json")
    operation = refresh_category(store, "Finance", now, now, fetcher, mode="live")
    if scenario in ("success", "result_conflict"):
        result = asyncio.run(operation)
        assert result.status == "updated"
        assert result.attempts == 1
    else:
        with pytest.raises(VideoStateUnavailable):
            asyncio.run(operation)

    saved = VideoState.model_validate_json(storage["payload"])
    reservation_failed = scenario.startswith("reservation_timeout")
    if reservation_failed:
        fetcher.assert_not_awaited()
    else:
        fetcher.assert_awaited_once_with("Finance")

    expected_attempts = 0 if scenario == "reservation_timeout" else 1
    if scenario == "result_conflict":
        expected_attempts += 1
    assert len(saved.attempts) == expected_attempts
    assert saved.budget == budget
    assert saved.quota_confirmed_at == now
    if scenario in ("success", "result_conflict"):
        assert saved.categories["Finance"].snapshot.videos == [video]
        assert events.index("reservation_saved") < events.index("fetch")
        assert events.index("fetch") < events.index("result_saved")
    elif expected_attempts:
        assert saved.categories["Finance"].snapshot is None
    if scenario == "result_conflict":
        assert [a.id for a in saved.attempts].count("other-process") == 1
        assert saved.categories["Economy"].reservation_id == "other-process"
    expected_writes = 3 if scenario == "result_conflict" else 1 if reservation_failed else 2
    assert client.put_object.call_count == expected_writes
    assert client.get_object.call_count == expected_writes
    assert all(body.closed for body in bodies)
