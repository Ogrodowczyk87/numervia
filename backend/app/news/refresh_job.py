"""Run one scheduled news refresh using durable S3 state."""

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any

from app.content.schedule import read_scheduled_time
from app.news.policy import LIVE_FEEDS
from app.news.providers import Feed, NewsArticle, Provider
from app.news.refresh import TOLERANCE, refresh_feed, slot_at, utc
from app.news.s3_store import S3NewsStore
from app.news.state import FeedKey


def current_time() -> datetime:
    return datetime.now(UTC)


async def run_news_job(
    event: dict[str, Any],
    store: S3NewsStore,
    fetch: Callable[[Provider, Feed], Awaitable[list[NewsArticle]]],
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
        raise ValueError("Scheduled news refresh requires live state")

    def last_refresh(key: FeedKey) -> datetime:
        record = state.feeds.get(key)

        if record is None or record.snapshot is None:
            return datetime.min.replace(tzinfo=UTC)

        return record.snapshot.fetched_at

    results = []

    for key in sorted(LIVE_FEEDS, key=last_refresh):
        result = await refresh_feed(
            store,
            key,
            scheduled_at,
            utc(clock()),
            fetch,
            mode="live",
            clock=clock,
        )
        results.append(
            {
                "feed": key,
                "status": result.status,
                "attempts": result.attempts,
                "budget_warning": result.budget_warning,
            }
        )

    return {"status": "completed", "results": results}
