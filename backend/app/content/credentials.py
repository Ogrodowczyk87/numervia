"""Read provider credentials without exposing SDK errors or secret values."""

import re
from functools import lru_cache
from typing import Any

import boto3
from botocore.config import Config


@lru_cache(maxsize=1)
def get_parameter_client() -> Any:
    return boto3.client(
        "ssm",
        config=Config(
            connect_timeout=2,
            read_timeout=3,
            retries={"mode": "standard", "total_max_attempts": 1},
        ),
    )


def read_provider_credential(name: str) -> str:
    if not re.fullmatch(r"/numervia/providers/[a-z]+", name):
        raise ValueError("Invalid provider parameter name")

    try:
        parameter = get_parameter_client().get_parameter(
            Name=name, WithDecryption=True
        )["Parameter"]
        value = parameter["Value"]
        if parameter["Type"] != "SecureString" or not isinstance(value, str):
            raise ValueError("Invalid credential")
        if not value.strip():
            raise ValueError("Empty credential")
        return value
    except Exception:  # noqa: BLE001 — redact all errors at the credential boundary
        raise RuntimeError("Provider credential is unavailable") from None
