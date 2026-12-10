from unittest.mock import Mock

import pytest
from botocore.exceptions import ClientError, ReadTimeoutError

from app.content.s3_reader import MAX_STATE_BYTES
from app.content.s3_writer import (
    S3StateConflict,
    S3WriteUnavailable,
    write_s3_object,
)


@pytest.mark.parametrize(
    "scenario",
    [
        "success",
        "size_boundary",
        "precondition_failed",
        "conditional_conflict",
        "access_denied",
        "timeout",
        "os_error",
        "empty_etag",
        "blank_etag",
        "oversized",
    ],
)
def test_conditional_s3_write(scenario):
    client = Mock()
    payload = b'{"mode":"live"}'
    etag = '"previous-etag"'
    original_error = None
    expected_error = None

    if scenario == "size_boundary":
        payload = b"x" * MAX_STATE_BYTES
    elif scenario in ("precondition_failed", "conditional_conflict", "access_denied"):
        codes = {
            "precondition_failed": "PreconditionFailed",
            "conditional_conflict": "ConditionalRequestConflict",
            "access_denied": "AccessDenied",
        }
        original_error = ClientError(
            {"Error": {"Code": codes[scenario], "Message": "Simulated error"}},
            "PutObject",
        )
        expected_error = (
            S3WriteUnavailable if scenario == "access_denied" else S3StateConflict
        )
    elif scenario == "timeout":
        original_error = ReadTimeoutError(endpoint_url="https://example.com")
        expected_error = S3WriteUnavailable
    elif scenario == "os_error":
        original_error = OSError("Simulated connection failure")
        expected_error = S3WriteUnavailable
    elif scenario in ("empty_etag", "blank_etag"):
        etag = "" if scenario == "empty_etag" else "   "
        expected_error = ValueError
    elif scenario == "oversized":
        payload = b"x" * (MAX_STATE_BYTES + 1)
        expected_error = ValueError

    if original_error is not None:
        client.put_object.side_effect = original_error

    if expected_error is not None:
        with pytest.raises(expected_error) as caught:
            write_s3_object(client, "example-state", "news/state.json", payload, etag)

        if original_error is not None:
            assert caught.value.__cause__ is original_error
    else:
        assert write_s3_object(
            client, "example-state", "news/state.json", payload, etag
        ) is None

    if expected_error is ValueError:
        client.put_object.assert_not_called()
    else:
        client.put_object.assert_called_once_with(
            Bucket="example-state",
            Key="news/state.json",
            Body=payload,
            ContentType="application/json",
            IfMatch=etag,
        )
