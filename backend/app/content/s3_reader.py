"""Read saved state from S3 without modifying it."""

from contextlib import closing
from dataclasses import dataclass
from typing import Any

from botocore.exceptions import BotoCoreError, ClientError

MAX_STATE_BYTES = 1024 * 1024


class S3StateUnavailable(RuntimeError):
    pass


@dataclass(frozen=True)
class S3Object:
    payload: bytes
    etag: str


def read_s3_object(
    client: Any,
    bucket: str,
    key: str,
) -> bytes:
    try:
        response = client.get_object(
            Bucket=bucket,
            Key=key,
        )

        with closing(response["Body"]) as body:
            if response["ContentLength"] > MAX_STATE_BYTES:
                raise ValueError("State exceeds size limit")

            payload = body.read(MAX_STATE_BYTES + 1)

        if len(payload) > MAX_STATE_BYTES:
            raise ValueError("State exceeds size limit")

        return payload

    except (BotoCoreError, ClientError, OSError, ValueError) as error:
        raise S3StateUnavailable(
            "Saved state could not be read from S3"
        ) from error


def read_s3_object_with_etag(
    client: Any,
    bucket: str,
    key: str,
) -> S3Object:
    try:
        response = client.get_object(
            Bucket=bucket,
            Key=key,
        )

        with closing(response["Body"]) as body:
            etag = response.get("ETag")

            if not isinstance(etag, str) or not etag.strip():
                raise ValueError("ETag is missing or invalid")

            if response["ContentLength"] > MAX_STATE_BYTES:
                raise ValueError("State exceeds size limit")

            payload = body.read(MAX_STATE_BYTES + 1)

        if len(payload) > MAX_STATE_BYTES:
            raise ValueError("State exceeds size limit")

        return S3Object(payload=payload, etag=etag)

    except (BotoCoreError, ClientError, OSError, ValueError) as error:
        raise S3StateUnavailable(
            "Saved state could not be read from S3"
        ) from error
