"""Create saved state only when the S3 object does not exist."""

from typing import Any

from botocore.exceptions import BotoCoreError, ClientError

from app.content.s3_reader import MAX_STATE_BYTES
from app.content.s3_writer import S3WriteUnavailable


class S3InitializationConflict(RuntimeError):
    pass


def create_s3_object(
    client: Any,
    bucket: str,
    key: str,
    payload: bytes,
) -> None:
    if len(payload) > MAX_STATE_BYTES:
        raise ValueError("State exceeds size limit")

    try:
        client.put_object(
            Bucket=bucket,
            Key=key,
            Body=payload,
            ContentType="application/json",
            IfNoneMatch="*",
        )
    except ClientError as error:
        code = error.response.get("Error", {}).get("Code")

        if code in ("PreconditionFailed", "ConditionalRequestConflict"):
            raise S3InitializationConflict(
                "State already exists or initialization conflicted"
            ) from error

        raise S3WriteUnavailable(
            "State initialization could not be confirmed"
        ) from error
    except (BotoCoreError, OSError) as error:
        raise S3WriteUnavailable(
            "State initialization could not be confirmed"
        ) from error