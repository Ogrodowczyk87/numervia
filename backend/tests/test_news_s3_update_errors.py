from io import BytesIO
from unittest.mock import Mock

import pytest
from botocore.exceptions import ClientError, ReadTimeoutError

from app.news.s3_store import S3NewsStore
from app.news.state import NewsState
from app.news.store import StateUnavailable


@pytest.mark.parametrize(
    "scenario",
    ["repeated_conflicts", "write_timeout", "invalid_state"],
)
def test_news_update_stops_on_failure(scenario):
    payload = NewsState(mode="live").model_dump_json().encode()
    if scenario == "invalid_state":
        payload = b"invalid JSON"

    bodies = []

    def get_object(**kwargs):
        body = BytesIO(payload)
        bodies.append(body)
        return {
            "Body": body,
            "ContentLength": len(payload),
            "ETag": '"example-etag"',
        }

    client = Mock()
    client.get_object.side_effect = get_object
    if scenario == "repeated_conflicts":
        client.put_object.side_effect = ClientError(
            {"Error": {"Code": "PreconditionFailed"}},
            "PutObject",
        )
    elif scenario == "write_timeout":
        client.put_object.side_effect = ReadTimeoutError(
            endpoint_url="https://example.com"
        )

    change = Mock(return_value="prepared")
    store = S3NewsStore(client, "example-state", "news/state.json")

    with pytest.raises(StateUnavailable) as caught:
        store.update(change)

    assert caught.value.__cause__ is not None
    assert all(body.closed for body in bodies)

    if scenario == "repeated_conflicts":
        assert client.get_object.call_count == 3
        assert client.put_object.call_count == 3
        assert change.call_count == 3
    elif scenario == "write_timeout":
        client.get_object.assert_called_once()
        client.put_object.assert_called_once()
        change.assert_called_once()
    else:
        client.get_object.assert_called_once()
        client.put_object.assert_not_called()
        change.assert_not_called()
