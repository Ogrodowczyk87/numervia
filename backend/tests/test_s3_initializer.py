from unittest.mock import Mock

import pytest
from botocore.exceptions import ClientError, ReadTimeoutError

from app.content.s3_initializer import S3InitializationConflict, create_s3_object
from app.content.s3_reader import MAX_STATE_BYTES
from app.content.s3_writer import S3WriteUnavailable


@pytest.mark.parametrize(
    "scenario",
    [
        "success",
        "size_boundary",
        "already_exists",
        "conditional_conflict",
        "access_denied",
        "timeout",
        "os_error",
        "oversized",
    ],
)
def test_s3_initialization_requires_absent_object(scenario):
    client = Mock()
    payload = b'{"mode":"live"}'
    expected_error = None
    original_error = None

    if scenario == "size_boundary":
        payload = b"x" * MAX_STATE_BYTES
    elif scenario == "oversized":
        payload = b"x" * (MAX_STATE_BYTES + 1)
        expected_error = ValueError
    elif scenario in ("already_exists", "conditional_conflict", "access_denied"):
        codes = {
            "already_exists": "PreconditionFailed",
            "conditional_conflict": "ConditionalRequestConflict",
            "access_denied": "AccessDenied",
        }
        original_error = ClientError(
            {"Error": {"Code": codes[scenario], "Message": "Simulated error"}},
            "PutObject",
        )
        expected_error = (
            S3WriteUnavailable if scenario == "access_denied" else S3InitializationConflict
        )
    elif scenario == "timeout":
        original_error = ReadTimeoutError(endpoint_url="https://example.com")
        expected_error = S3WriteUnavailable
    elif scenario == "os_error":
        original_error = OSError("Simulated connection failure")
        expected_error = S3WriteUnavailable

    if original_error is not None:
        client.put_object.side_effect = original_error

    if expected_error is None:
        assert create_s3_object(
            client, "example-state", "news/state.json", payload
        ) is None
    else:
        with pytest.raises(expected_error) as caught:
            create_s3_object(client, "example-state", "news/state.json", payload)
        if original_error is not None:
            assert caught.value.__cause__ is original_error

    if scenario == "oversized":
        client.put_object.assert_not_called()
    else:
        client.put_object.assert_called_once_with(
            Bucket="example-state",
            Key="news/state.json",
            Body=payload,
            ContentType="application/json",
            IfNoneMatch="*",
        )
    client.get_object.assert_not_called()
