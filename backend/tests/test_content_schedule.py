from datetime import UTC, datetime

import pytest

from app.content.schedule import read_scheduled_time


@pytest.mark.parametrize(
    ("event", "expected"),
    [
        (
            {"time": "2026-12-13T12:00:00Z"},
            datetime(2026, 12, 13, 12, tzinfo=UTC),
        ),
        (
            {"time": "2026-12-13T14:00:00+02:00"},
            datetime(2026, 12, 13, 12, tzinfo=UTC),
        ),
        ({}, None),
        ({"time": ""}, None),
        ({"time": "   "}, None),
        ({"time": None}, None),
        ({"time": 123}, None),
        ({"time": "invalid-date"}, None),
        ({"time": "2026-12-13T12:00:00"}, None),
    ],
)
def test_read_scheduled_time(event, expected):
    if expected is None:
        with pytest.raises(ValueError):
            read_scheduled_time(event)
    else:
        result = read_scheduled_time(event)

        assert result == expected
        assert result.tzinfo is UTC
