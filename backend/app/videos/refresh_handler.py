"""AWS entry point for video refresh; credentials stay out of public API."""

import asyncio
from typing import Any

from app.content.credentials import read_provider_credential
from app.content.refresh_runtime import is_due, required_setting, state_location
from app.content.s3_client import get_s3_client
from app.videos.refresh import fetch_live
from app.videos.refresh_job import current_time, run_video_job
from app.videos.s3_store import S3VideoStore
from app.videos.state import Category


def handler(event: dict[str, Any], context: Any) -> dict:
    try:
        if not is_due(event, current_time()):
            return {"status": "skipped", "results": []}
        bucket, key = state_location("VIDEOS_STATE_KEY")
        token = read_provider_credential(required_setting("YOUTUBE_PARAMETER"))
        store = S3VideoStore(get_s3_client(), bucket, key)

        async def fetch(category: Category) -> list:
            return await fetch_live(category, token, current_time())

        return asyncio.run(run_video_job(event, store, fetch, clock=current_time))
    except Exception:  # noqa: BLE001 — redact all errors at the credential boundary
        raise RuntimeError("Video refresh failed; inspect configuration and state") from None
