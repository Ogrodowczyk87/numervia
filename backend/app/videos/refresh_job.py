"""Run one scheduled video refresh using durable S3 state."""

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any

from app.content.schedule import read_scheduled_time
from app.videos.refresh import TOLERANCE, refresh_category, slot_at, utc
from app.videos.s3_store import S3VideoStore
from app.videos.state import CATEGORIES, Category, Video


def current_time() -> datetime:
    return datetime.now(UTC)


async def run_video_job(
    event: dict[str, Any],
    store: S3VideoStore,
    fetch: Callable[[Category], Awaitable[list[Video]]],
    *,
    clock: Callable[[], datetime] = current_time,
) -> dict:
    scheduled_at = read_scheduled_time(event)
    now = utc(clock())

    if (
        scheduled_at != slot_at(scheduled_at)
        or not scheduled_at <= now <= scheduled_at + TOLERANCE
    ):
        return {"status": "skipped", "results": []}

    state = store.read()

    if state.mode != "live":
        raise ValueError("Scheduled video refresh requires live state")

    if state.budget is None or state.quota_confirmed_at is None:
        raise ValueError(
            "Scheduled video refresh requires verified quota configuration"
        )

    def last_refresh(category: Category) -> datetime:
        record = state.categories.get(category)

        if record is None or record.snapshot is None:
            return datetime.min.replace(tzinfo=UTC)

        return record.snapshot.updated_at

    results = []

    for category in sorted(CATEGORIES, key=last_refresh):
        result = await refresh_category(
            store,
            category,
            scheduled_at,
            utc(clock()),
            fetch,
            mode="live",
            clock=clock,
        )
        results.append(
            {
                "category": category,
                "status": result.status,
                "attempts": result.attempts,
                "budget_warning": result.budget_warning,
            }
        )

    return {"status": "completed", "results": results}
