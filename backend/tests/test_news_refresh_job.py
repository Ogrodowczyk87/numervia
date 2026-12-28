import asyncio
from datetime import UTC, datetime, timedelta
from io import BytesIO
from unittest.mock import AsyncMock, Mock

import pytest

from app.news.policy import LIVE_FEEDS as FEEDS
from app.news.providers import NewsArticle
from app.news.refresh_job import run_news_job
from app.news.s3_store import S3NewsStore
from app.news.state import NewsSnapshot, NewsState, StoredFeed


@pytest.mark.parametrize(
    "scenario",
    ["late", "early", "off_slot", "demo", "success", "oldest_first", "duplicate"],
)
def test_news_job_checks_schedule_and_refreshes_without_duplicate_requests(scenario):
    scheduled_at = datetime(2026, 12, 25, 12, tzinfo=UTC)
    now = scheduled_at
    if scenario == "late":
        now += timedelta(minutes=5, seconds=1)
    elif scenario == "early":
        now -= timedelta(seconds=1)
    elif scenario == "off_slot":
        scheduled_at += timedelta(minutes=1)
        now = scheduled_at

    initial = NewsState(mode="demo" if scenario == "demo" else "live")
    if scenario == "oldest_first":
        for key, age in (("govuk:overview", 1), ("govuk:housing", 3)):
            fetched = now - timedelta(hours=age)
            initial.feeds[key] = StoredFeed(
                snapshot=NewsSnapshot(
                    articles=[],
                    fetched_at=fetched,
                    fresh_until=fetched + timedelta(hours=6),
                    serve_until=fetched + timedelta(hours=24),
                )
            )

    storage = {"payload": initial.model_dump_json().encode(), "version": 0}
    bodies = []

    def get_object(**kwargs):
        assert kwargs == {"Bucket": "example-state", "Key": "news/state.json"}
        body = BytesIO(storage["payload"])
        bodies.append(body)
        return {
            "Body": body,
            "ContentLength": len(storage["payload"]),
            "ETag": f'"version-{storage["version"]}"',
        }

    def put_object(**kwargs):
        assert kwargs["Bucket"] == "example-state"
        assert kwargs["Key"] == "news/state.json"
        assert kwargs["IfMatch"] == f'"version-{storage["version"]}"'
        NewsState.model_validate_json(kwargs["Body"])
        storage["payload"] = kwargs["Body"]
        storage["version"] += 1
        return {}

    async def fetch(provider, feed):
        committed = NewsState.model_validate_json(storage["payload"])
        record = committed.feeds[f"{provider}:{feed}"]
        assert record.last_attempt_slot == scheduled_at
        assert any(
            attempt.id == record.reservation_id
            for attempt in committed.providers[provider].attempts
        )
        return [
            NewsArticle(
                title="Example mortgage headline" if feed == "housing" else "Example headline",
                url=f"https://example.com/{provider}/{feed}",
                source="example.com",
                published_at=now.isoformat(),
                provider=provider,
            )
        ]

    client = Mock()
    client.get_object.side_effect = get_object
    client.put_object.side_effect = put_object
    store = S3NewsStore(client, "example-state", "news/state.json")
    fetcher = AsyncMock(side_effect=fetch)
    event = {"time": scheduled_at.isoformat()}
    operation = run_news_job(event, store, fetcher, clock=lambda: now)

    if scenario in ("late", "early", "off_slot"):
        assert asyncio.run(operation) == {"status": "skipped", "results": []}
        client.get_object.assert_not_called()
        client.put_object.assert_not_called()
        fetcher.assert_not_awaited()
    elif scenario == "demo":
        with pytest.raises(ValueError, match="requires live state"):
            asyncio.run(operation)
        client.get_object.assert_called_once()
        client.put_object.assert_not_called()
        fetcher.assert_not_awaited()
    else:
        result = asyncio.run(operation)
        expected_order = (
            ["govuk:housing", "govuk:overview"]
            if scenario == "oldest_first"
            else list(FEEDS)
        )
        assert result["status"] == "completed"
        assert [item["feed"] for item in result["results"]] == expected_order
        assert all(item["status"] == "updated" for item in result["results"])
        assert [
            f"{call.args[0]}:{call.args[1]}" for call in fetcher.await_args_list
        ] == expected_order
        assert client.put_object.call_count == 4

        if scenario == "duplicate":
            repeated = asyncio.run(run_news_job(event, store, fetcher, clock=lambda: now))
            assert all(item["status"] == "skipped" for item in repeated["results"])

        assert fetcher.await_count == 2
        saved = NewsState.model_validate_json(storage["payload"])
        assert len(saved.providers["marketaux"].attempts) == 0
        assert len(saved.providers["currents"].attempts) == 0
        assert len(saved.providers["govuk"].attempts) == 2
        assert all(saved.feeds[key].snapshot is not None for key in FEEDS)

    assert all(body.closed for body in bodies)
