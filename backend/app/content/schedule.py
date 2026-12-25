"""Read the scheduled execution time from a refresh event."""

from datetime import UTC, datetime
from typing import Any


def read_scheduled_time(event: dict[str, Any]) -> datetime:
    value = event.get("time")

    if not isinstance(value, str) or not value.strip():
        raise ValueError("Scheduled event must contain a time")

    scheduled_at = datetime.fromisoformat(value)

    if scheduled_at.tzinfo is None or scheduled_at.utcoffset() is None:
        raise ValueError("Scheduled event time must include a timezone")

    return scheduled_at.astimezone(UTC)