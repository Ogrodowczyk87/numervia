from datetime import UTC, datetime
from io import BytesIO
from unittest.mock import Mock

import pytest
from botocore.exceptions import ClientError, ReadTimeoutError

from app.videos.s3_store import S3VideoStore
from app.videos.state import SavedCategory, VideoAttempt, VideoBudget, VideoState
from app.videos.store import VideoStateUnavailable


@pytest.mark.parametrize(
    "scenario",
    ["success", "conflict", "repeated_conflicts", "write_timeout", "invalid_state"],
)
def test_video_update_preserves_budget_and_handles_failures(scenario):
    now = datetime(2026, 12, 12, 12, tzinfo=UTC)
    budget = VideoBudget(daily_quota=100, cost_per_search=1, request_budget=80)
    initial = VideoState(mode="live", budget=budget, quota_confirmed_at=now)
    newer = initial.model_copy(deep=True)
    newer.attempts.append(
        VideoAttempt(id="other-process", category="Economy", at=now, slot=now)
    )
    newer.categories["Economy"] = SavedCategory(reservation_id="other-process")

    bodies = []

    def get_object(**kwargs):
        state = newer if scenario == "conflict" and bodies else initial
        payload = state.model_dump_json().encode()
        if scenario == "invalid_state":
            payload = b"invalid JSON"
        body = BytesIO(payload)
        etag = f'"version-{len(bodies)}"'
        bodies.append(body)
        return {"Body": body, "ContentLength": len(payload), "ETag": etag}

    client = Mock()
    client.get_object.side_effect = get_object
    conflict = ClientError({"Error": {"Code": "PreconditionFailed"}}, "PutObject")
    if scenario == "conflict":
        client.put_object.side_effect = [conflict, {}]
    elif scenario == "repeated_conflicts":
        client.put_object.side_effect = conflict
    elif scenario == "write_timeout":
        client.put_object.side_effect = ReadTimeoutError(
            endpoint_url="https://example.com"
        )

    def reserve(state: VideoState) -> int:
        state.attempts.append(
            VideoAttempt(id="our-process", category="Finance", at=now, slot=now)
        )
        state.categories["Finance"] = SavedCategory(reservation_id="our-process")
        return len(state.attempts)

    change = Mock(side_effect=reserve)
    store = S3VideoStore(client, "example-state", "videos/state.json")
    if scenario in ("success", "conflict"):
        result = store.update(change)
        expected_ids = ["other-process", "our-process"] if scenario == "conflict" else ["our-process"]
        saved = VideoState.model_validate_json(client.put_object.call_args.kwargs["Body"])
        assert [attempt.id for attempt in saved.attempts] == expected_ids
        assert result == len(expected_ids)
        assert saved.categories["Finance"].reservation_id == "our-process"
        if scenario == "conflict":
            assert saved.categories["Economy"].reservation_id == "other-process"
    else:
        with pytest.raises(VideoStateUnavailable) as caught:
            store.update(change)
        assert caught.value.__cause__ is not None

    reads = 2 if scenario == "conflict" else 3 if scenario == "repeated_conflicts" else 1
    writes = 0 if scenario == "invalid_state" else reads
    assert client.get_object.call_count == reads
    assert client.put_object.call_count == writes
    assert change.call_count == writes
    assert all(body.closed for body in bodies)

    for call in client.get_object.call_args_list:
        assert call.kwargs == {"Bucket": "example-state", "Key": "videos/state.json"}
    for index, call in enumerate(client.put_object.call_args_list):
        assert call.kwargs["Bucket"] == "example-state"
        assert call.kwargs["Key"] == "videos/state.json"
        assert call.kwargs["IfMatch"] == f'"version-{index}"'
        saved = VideoState.model_validate_json(call.kwargs["Body"])
        assert saved.budget == budget
        assert saved.quota_confirmed_at == now
        assert saved.mode == "live"
