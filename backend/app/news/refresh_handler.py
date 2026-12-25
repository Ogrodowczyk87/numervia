"""AWS entry point for news refresh; never return provider error details."""

import asyncio
from typing import Any

from app.content.credentials import read_provider_credential
from app.content.refresh_runtime import is_due, required_setting, state_location
from app.content.s3_client import get_s3_client
from app.news.providers import Feed, Provider
from app.news.refresh import fetch_live
from app.news.refresh_job import current_time, run_news_job
from app.news.s3_store import S3NewsStore


def handler(event: dict[str, Any], context: Any) -> dict:
    try:
        if not is_due(event, current_time()):
            return {"status": "skipped", "results": []}
        bucket, key = state_location("NEWS_STATE_KEY")
        tokens = {
            "marketaux": read_provider_credential(required_setting("MARKETAUX_PARAMETER")),
            "currents": read_provider_credential(required_setting("CURRENTS_PARAMETER")),
        }
        store = S3NewsStore(get_s3_client(), bucket, key)

        async def fetch(provider: Provider, feed: Feed) -> list:
            return await fetch_live(provider, feed, tokens[provider])

        return asyncio.run(run_news_job(event, store, fetch, clock=current_time))
    except Exception:  # noqa: BLE001 — redact all errors at the credential boundary
        raise RuntimeError("News refresh failed; inspect configuration and state") from None
