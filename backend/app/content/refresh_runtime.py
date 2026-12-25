"""Validate refresh configuration and reject events before opening clients."""

import os
from datetime import datetime, timedelta
from typing import Any

from app.content.schedule import read_scheduled_time


def is_due(event: dict[str, Any], now: datetime) -> bool:
    scheduled = read_scheduled_time(event)
    return (
        scheduled.hour % 6 == 0
        and scheduled.minute == scheduled.second == scheduled.microsecond == 0
        and scheduled <= now <= scheduled + timedelta(minutes=5)
    )


def required_setting(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise ValueError("Refresh configuration is incomplete")
    return value


def state_location(key_setting: str) -> tuple[str, str]:
    if required_setting("CONTENT_STATE_BACKEND") != "s3":
        raise ValueError("Scheduled refresh requires S3")
    return required_setting("CONTENT_STATE_BUCKET"), required_setting(key_setting)
