"""Explicit one-off local preview; API reads never invoke providers."""

import argparse
import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path

from app.news.govuk_images import enrich_images
from app.news.policy import LIVE_FEEDS, LIVE_PROVIDERS, clear_unapproved_snapshots
from app.news.refresh import fetch_live, refresh_feed, slot_at
from app.news.state import NewsState
from app.news.store import FileNewsStore

BACKEND_PATH = Path(__file__).resolve().parents[2]
LIVE_PATH = BACKEND_PATH / ".local" / "news-live.json"
PREVIEW_MARKER = BACKEND_PATH / ".local" / "news-preview.enabled"


async def prepare_preview(
    *,
    allow_live: bool,
    confirm_quota_ready: bool,
    path: Path = LIVE_PATH,
    marker: Path = PREVIEW_MARKER,
    fetcher=fetch_live,
) -> None:
    if not allow_live:
        raise ValueError("Explicit live request permission is required")
    keys = list(LIVE_FEEDS)
    store = FileNewsStore(path)
    if not path.exists():
        if not confirm_quota_ready:
            raise ValueError("First initialization requires quota confirmation")
        store.initialize(NewsState(mode="live"))
    if store.read().mode != "live":
        raise ValueError("Preview requires a separate live ledger")
    store.update(clear_unapproved_snapshots)

    async def fetch(provider, feed):
        articles = await fetcher(provider, feed)
        return await enrich_images(store, articles, feed) if fetcher is fetch_live else articles

    for key in keys:
        now = datetime.now(UTC)
        result = await refresh_feed(
            store, key, slot_at(now), now, fetch,
            mode="live", manual=True, clock=lambda: datetime.now(UTC),
        )
        print(json.dumps({"feed": key, "status": result.status, "attempts": result.attempts}))

    now = datetime.now(UTC)
    usable = any(
        record.snapshot and record.snapshot.articles
        and record.snapshot.fetched_at <= now < record.snapshot.serve_until
        for key, record in store.read().feeds.items()
        if key.split(":")[0] in LIVE_PROVIDERS
    )
    if not usable:
        raise ValueError("No usable headlines; ledger preserved for later retry")
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text("Local saved news preview enabled.\n")
    print("Saved preview enabled for local API. No automatic provider refresh.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-live", action="store_true")
    parser.add_argument("--confirm-quota-ready", action="store_true")
    args = parser.parse_args()
    try:
        asyncio.run(prepare_preview(
            allow_live=args.allow_live,
            confirm_quota_ready=args.confirm_quota_ready,
        ))
    except (OSError, ValueError, RuntimeError):
        # Never print provider URLs, tokens or response bodies.
        parser.exit(1, "Preview could not be prepared. Check source availability and saved state.\n")


if __name__ == "__main__":
    main()
