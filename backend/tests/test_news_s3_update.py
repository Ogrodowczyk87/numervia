from datetime import UTC, datetime
from io import BytesIO
from unittest.mock import Mock

import pytest
from botocore.exceptions import ClientError

from app.news.s3_store import S3NewsStore
from app.news.state import Attempt, NewsState


@pytest.mark.parametrize("conflict", [False, True])
def test_news_update_preserves_concurrent_reservations(conflict):
    now = datetime(2026, 12, 12, 12, tzinfo=UTC)

    initial = NewsState(mode="live")
    newer = NewsState(mode="live")
    newer.providers["marketaux"].attempts.append(
        Attempt(
            id="other-process",
            provider="marketaux",
            feed="overview",
            at=now,
            slot=now,
        )
    )

    states = [initial, newer] if conflict else [initial]
    bodies = []
    responses = []
    for index, state in enumerate(states):
        payload = state.model_dump_json().encode()
        body = BytesIO(payload)
        bodies.append(body)
        responses.append(
            {
                "Body": body,
                "ContentLength": len(payload),
                "ETag": f'"version-{index}"',
            }
        )

    client = Mock()
    client.get_object.side_effect = responses
    if conflict:
        client.put_object.side_effect = [
            ClientError(
                {"Error": {"Code": "PreconditionFailed"}},
                "PutObject",
            ),
            {},
        ]

    def reserve(state: NewsState) -> int:
        state.providers["marketaux"].attempts.append(
            Attempt(
                id="our-process",
                provider="marketaux",
                feed="overview",
                at=now,
                slot=now,
            )
        )
        return len(state.providers["marketaux"].attempts)

    store = S3NewsStore(client, "example-state", "news/state.json")
    result = store.update(reserve)

    expected_ids = ["other-process", "our-process"] if conflict else ["our-process"]
    last_write = client.put_object.call_args.kwargs
    saved = NewsState.model_validate_json(last_write["Body"])

    assert [
        attempt.id for attempt in saved.providers["marketaux"].attempts
    ] == expected_ids
    assert result == len(expected_ids)
    assert last_write["Bucket"] == "example-state"
    assert last_write["Key"] == "news/state.json"
    assert last_write["IfMatch"] == ('"version-1"' if conflict else '"version-0"')
    assert client.get_object.call_count == (2 if conflict else 1)
    assert client.put_object.call_count == (2 if conflict else 1)
    assert all(body.closed for body in bodies)
