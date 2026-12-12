import asyncio
from datetime import UTC, datetime
from io import BytesIO
from unittest.mock import AsyncMock, Mock

import pytest
from botocore.exceptions import ClientError, ReadTimeoutError

from app.news.providers import NewsArticle
from app.news.refresh import refresh_feed
from app.news.s3_store import S3NewsStore
from app.news.state import Attempt, NewsState
from app.news.store import StateUnavailable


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
def test_news_s3_refresh_requires_committed_reservation(scenario):
    now = datetime(2026, 12, 12, 12, tzinfo=UTC)
    storage = {"payload": NewsState(mode="live").model_dump_json().encode(), "version": 0}
    bodies = []
    events = []
    article = NewsArticle(
        title="Example saved headline",
        url="https://example.com/news",
        source="example.com",
        published_at=now.isoformat(),
        provider="marketaux",
    )

    def get_object(**kwargs):
        assert kwargs == {"Bucket": "example-state", "Key": "news/state.json"}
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
        assert kwargs["Key"] == "news/state.json"
        assert kwargs["IfMatch"] == f'"version-{storage["version"]}"'
        state = NewsState.model_validate_json(kwargs["Body"])
        is_result = state.feeds["marketaux:overview"].snapshot is not None
        if not is_result and scenario == "reservation_timeout":
            events.append("reservation_timeout")
            raise ReadTimeoutError(endpoint_url="https://example.com")
        if is_result and scenario == "result_timeout":
            events.append("result_timeout")
            raise ReadTimeoutError(endpoint_url="https://example.com")
        if is_result and scenario == "result_conflict" and "conflict" not in events:
            concurrent = NewsState.model_validate_json(storage["payload"])
            concurrent.providers["currents"].attempts.append(
                Attempt(
                    id="other-process",
                    provider="currents",
                    feed="housing",
                    at=now,
                    slot=now,
                )
            )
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

    async def fetch(provider, feed):
        assert (provider, feed) == ("marketaux", "overview")
        committed = NewsState.model_validate_json(storage["payload"])
        attempts = committed.providers["marketaux"].attempts
        assert len(attempts) == 1
        record = committed.feeds["marketaux:overview"]
        assert record.reservation_id == attempts[0].id
        assert record.snapshot is None
        assert events[-1] == "reservation_saved"
        events.append("fetch")
        return [article]

    client = Mock()
    client.get_object.side_effect = get_object
    client.put_object.side_effect = put_object
    fetcher = AsyncMock(side_effect=fetch)
    store = S3NewsStore(client, "example-state", "news/state.json")
    operation = refresh_feed(
        store, "marketaux:overview", now, now, fetcher, mode="live"
    )
    if scenario in ("success", "result_conflict"):
        result = asyncio.run(operation)
        assert result.status == "updated"
        assert result.attempts == 1
    else:
        with pytest.raises(StateUnavailable):
            asyncio.run(operation)

    saved = NewsState.model_validate_json(storage["payload"])
    reservation_failed = scenario.startswith("reservation_timeout")
    if reservation_failed:
        fetcher.assert_not_awaited()
    else:
        fetcher.assert_awaited_once_with("marketaux", "overview")

    expected_attempts = 0 if scenario == "reservation_timeout" else 1
    assert len(saved.providers["marketaux"].attempts) == expected_attempts
    if scenario in ("success", "result_conflict"):
        assert saved.feeds["marketaux:overview"].snapshot.articles == [article]
        assert events.index("reservation_saved") < events.index("fetch")
        assert events.index("fetch") < events.index("result_saved")
    elif expected_attempts:
        assert saved.feeds["marketaux:overview"].snapshot is None
    if scenario == "result_conflict":
        assert [a.id for a in saved.providers["currents"].attempts] == ["other-process"]
    expected_writes = 3 if scenario == "result_conflict" else 1 if reservation_failed else 2
    assert client.put_object.call_count == expected_writes
    assert client.get_object.call_count == expected_writes
    assert all(body.closed for body in bodies)
