import asyncio
from datetime import UTC, datetime, timedelta
from io import BytesIO
from unittest.mock import AsyncMock, Mock

import pytest

from app.videos.refresh_job import run_video_job
from app.videos.s3_store import S3VideoStore
from app.videos.state import (
    CATEGORIES,
    SavedCategory,
    Video,
    VideoBudget,
    VideoSnapshot,
    VideoState,
)


@pytest.mark.parametrize(
    "scenario",
    [
        "late",
        "early",
        "off_slot",
        "demo",
        "missing_budget",
        "missing_quota_confirmation",
        "success",
        "oldest_first",
        "duplicate",
    ],
)
def test_video_job_checks_schedule_budget_and_duplicate_requests(scenario):
    scheduled_at = datetime(2026, 12, 25, 12, tzinfo=UTC)
    now = scheduled_at
    if scenario == "late":
        now += timedelta(minutes=5, seconds=1)
    elif scenario == "early":
        now -= timedelta(seconds=1)
    elif scenario == "off_slot":
        scheduled_at += timedelta(minutes=1)
        now = scheduled_at

    budget = VideoBudget(daily_quota=100, cost_per_search=1, request_budget=80)
    initial = VideoState(
        mode="demo" if scenario == "demo" else "live",
        budget=None if scenario == "missing_budget" else budget,
        quota_confirmed_at=None if scenario == "missing_quota_confirmation" else now,
    )
    if scenario == "oldest_first":
        for category, age in (("Finance", 1), ("Economy", 3)):
            fetched = now - timedelta(hours=age)
            initial.categories[category] = SavedCategory(
                snapshot=VideoSnapshot(
                    videos=[],
                    updated_at=fetched,
                    fresh_until=fetched + timedelta(hours=6),
                    serve_until=fetched + timedelta(hours=24),
                )
            )

    storage = {"payload": initial.model_dump_json().encode(), "version": 0}
    bodies = []

    def get_object(**kwargs):
        assert kwargs == {"Bucket": "example-state", "Key": "videos/state.json"}
        body = BytesIO(storage["payload"])
        bodies.append(body)
        return {
            "Body": body,
            "ContentLength": len(storage["payload"]),
            "ETag": f'"version-{storage["version"]}"',
        }

    def put_object(**kwargs):
        assert kwargs["Bucket"] == "example-state"
        assert kwargs["Key"] == "videos/state.json"
        assert kwargs["IfMatch"] == f'"version-{storage["version"]}"'
        VideoState.model_validate_json(kwargs["Body"])
        storage["payload"] = kwargs["Body"]
        storage["version"] += 1
        return {}

    async def fetch(category):
        committed = VideoState.model_validate_json(storage["payload"])
        record = committed.categories[category]
        assert record.last_attempt_slot == scheduled_at
        assert any(
            attempt.id == record.reservation_id and attempt.category == category
            for attempt in committed.attempts
        )
        assert committed.budget == budget
        return [
            Video(
                video_id=f"sample{CATEGORIES.index(category):05d}",
                title=f"Example {category} video",
                channel="Example channel",
                thumbnail_url="https://example.com/thumbnail.jpg",
                published_at=now,
                category=category,
            )
        ]

    client = Mock()
    client.get_object.side_effect = get_object
    client.put_object.side_effect = put_object
    store = S3VideoStore(client, "example-state", "videos/state.json")
    fetcher = AsyncMock(side_effect=fetch)
    event = {"time": scheduled_at.isoformat()}
    operation = run_video_job(event, store, fetcher, clock=lambda: now)

    if scenario in ("late", "early", "off_slot"):
        assert asyncio.run(operation) == {"status": "skipped", "results": []}
        client.get_object.assert_not_called()
        client.put_object.assert_not_called()
        fetcher.assert_not_awaited()
    elif scenario in ("demo", "missing_budget", "missing_quota_confirmation"):
        message = "requires live state" if scenario == "demo" else "requires verified quota"
        with pytest.raises(ValueError, match=message):
            asyncio.run(operation)
        client.get_object.assert_called_once()
        client.put_object.assert_not_called()
        fetcher.assert_not_awaited()
    else:
        result = asyncio.run(operation)
        expected_order = (
            ["Technology", "Economy", "Finance"]
            if scenario == "oldest_first"
            else list(CATEGORIES)
        )
        assert result["status"] == "completed"
        assert [item["category"] for item in result["results"]] == expected_order
        assert all(item["status"] == "updated" for item in result["results"])
        assert [call.args[0] for call in fetcher.await_args_list] == expected_order
        assert client.put_object.call_count == 6

        if scenario == "duplicate":
            repeated = asyncio.run(run_video_job(event, store, fetcher, clock=lambda: now))
            assert all(item["status"] == "skipped" for item in repeated["results"])

        assert fetcher.await_count == 3
        saved = VideoState.model_validate_json(storage["payload"])
        assert len(saved.attempts) == 3
        assert {attempt.category for attempt in saved.attempts} == set(CATEGORIES)
        assert saved.budget == budget
        assert saved.quota_confirmed_at == now
        assert all(saved.categories[category].snapshot is not None for category in CATEGORIES)

    assert all(body.closed for body in bodies)
