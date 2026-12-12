from io import BytesIO
from unittest.mock import Mock

import pytest
from botocore.exceptions import ClientError, ReadTimeoutError

from app.content.s3_reader import (
    MAX_STATE_BYTES,
    S3StateUnavailable,
    read_s3_object_with_etag,
)


@pytest.mark.parametrize(
    "scenario",
    [
        "valid",
        "missing_etag",
        "empty_etag",
        "blank_etag",
        "invalid_etag",
        "size_boundary",
        "declared_oversized",
        "actual_oversized",
        "stream_error",
        "timeout",
        "missing_object",
        "access_denied",
    ],
)
def test_s3_reader_returns_data_and_etag_or_fails_safely(scenario):
    payload = b'{"mode":"live"}'
    etag = '"example-etag"'
    if scenario == "size_boundary":
        payload = b"x" * MAX_STATE_BYTES
    elif scenario == "actual_oversized":
        payload = b"x" * (MAX_STATE_BYTES + 1)

    body = BytesIO(payload)
    response = {"Body": body, "ContentLength": len(payload), "ETag": etag}
    original_error = None
    if scenario == "missing_etag":
        del response["ETag"]
    elif scenario == "empty_etag":
        response["ETag"] = ""
    elif scenario == "blank_etag":
        response["ETag"] = "   "
    elif scenario == "invalid_etag":
        response["ETag"] = 123
    elif scenario == "declared_oversized":
        response["ContentLength"] = MAX_STATE_BYTES + 1
    elif scenario == "actual_oversized":
        response["ContentLength"] = 1
    elif scenario == "stream_error":
        original_error = OSError("Simulated stream failure")
        body = Mock()
        body.read.side_effect = original_error
        response["Body"] = body

    client = Mock()
    client.get_object.return_value = response
    if scenario in ("missing_object", "access_denied"):
        original_error = ClientError(
            {"Error": {
                "Code": "NoSuchKey" if scenario == "missing_object" else "AccessDenied",
                "Message": "Simulated S3 error",
            }},
            "GetObject",
        )
        client.get_object.side_effect = original_error
    elif scenario == "timeout":
        original_error = ReadTimeoutError(endpoint_url="https://example.com")
        client.get_object.side_effect = original_error

    if scenario in ("valid", "size_boundary"):
        result = read_s3_object_with_etag(client, "example-state", "news/state.json")
        assert result.payload == payload
        assert result.etag == etag
    else:
        with pytest.raises(S3StateUnavailable) as caught:
            read_s3_object_with_etag(client, "example-state", "news/state.json")
        if original_error is not None:
            assert caught.value.__cause__ is original_error
        else:
            assert isinstance(caught.value.__cause__, ValueError)

    client.get_object.assert_called_once_with(
        Bucket="example-state", Key="news/state.json"
    )
    if scenario == "stream_error":
        body.read.assert_called_once_with(MAX_STATE_BYTES + 1)
        body.close.assert_called_once_with()
    elif scenario not in ("missing_object", "access_denied", "timeout"):
        assert body.closed
