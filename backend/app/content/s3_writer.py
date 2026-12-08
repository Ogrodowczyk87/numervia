"""Write saved state only if the previously read ETag still matches."""

from typing import Any

from botocore.exceptions import BotoCoreError, ClientError

from app.content.s3_reader import MAX_STATE_BYTES


class S3StateConflict(RuntimeError):
    pass


class S3WriteUnavailable(RuntimeError):
    pass


def write_s3_object(
    client: Any,
    bucket: str,
    key: str,
    payload: bytes,
    etag: str,
) -> None:
    if not etag.strip():
        raise ValueError("ETag is required")

    if len(payload) > MAX_STATE_BYTES:
        raise ValueError("State exceeds size limit")

    try:
        client.put_object(
            Bucket=bucket,
            Key=key,
            Body=payload,
            ContentType="application/json",
            IfMatch=etag,
        )
    except ClientError as error:
        code = error.response.get("Error", {}).get("Code")

        if code in ("PreconditionFailed", "ConditionalRequestConflict"):
            raise S3StateConflict(
                "Saved state changed; read it again before writing"
            ) from error

        raise S3WriteUnavailable(
            "Saved state could not be written to S3"
        ) from error
    except (BotoCoreError, OSError) as error:
        raise S3WriteUnavailable(
            "Saved state could not be written to S3"
        ) from error
