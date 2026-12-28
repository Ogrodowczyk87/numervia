"""Optional GOV.UK lead images, with durable reservations before metadata reads."""

import json
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
from pydantic import HttpUrl

from app.content.updaters import NewsUpdater
from app.news.providers import Feed, NewsArticle
from app.news.refresh import LIMITS, slot_at
from app.news.state import Attempt

MAX_IMAGE_LOOKUPS = 3
MAX_METADATA_BYTES = 1024 * 1024


def lead_image(payload: dict) -> str | None:
    """Skip separately credited images until their reuse terms are confirmed."""
    details = payload.get("details", {})
    if not isinstance(details, dict):
        return None
    images = details.get("images", [])
    if not isinstance(images, list):
        return None
    for image in images:
        if not isinstance(image, dict) or image.get("type") != "lead":
            continue
        # GOV.UK publishes Crown content under OGL unless otherwise stated.
        # A caption/credit may state other rights; do not infer permission from it.
        if image.get("caption"):
            continue
        sources = image.get("sources", {})
        if not isinstance(sources, dict):
            continue
        for size in ("s630", "s465", "s300"):
            value = sources.get(size)
            if not isinstance(value, str):
                continue
            try:
                url = urlsplit(value)
                valid = (url.scheme == "https"
                         and url.hostname == "assets.publishing.service.gov.uk"
                         and not url.username and not url.password
                         and url.port in (None, 443)
                         and url.path.startswith("/media/")
                         and url.path.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))
                         and not url.query and not url.fragment)
            except ValueError:
                continue
            if valid:
                return value
    return None


def reserve_lookup(store: NewsUpdater, feed: Feed) -> bool:
    now = datetime.now(UTC)

    def reserve(state):
        budget = state.providers.get("govuk")
        if state.mode != "live" or budget is None or budget.provider_disabled:
            return False
        if budget.provider_blocked_until and now < budget.provider_blocked_until:
            return False
        if any(attempt.at > now for attempt in budget.attempts):
            return False
        if sum(a.at > now - timedelta(hours=24) for a in budget.attempts) >= LIMITS["govuk"]:
            return False
        budget.attempts.append(Attempt(
            id=str(uuid4()), provider="govuk", feed=feed, at=now, slot=slot_at(now),
        ))
        return True

    return store.update(reserve)


async def enrich_images(store: NewsUpdater, articles: list[NewsArticle], feed: Feed) -> list[NewsArticle]:
    candidates = [a for a in articles if a.provider == "govuk" and not a.image_url
                  and urlsplit(str(a.url)).hostname == "www.gov.uk"][:MAX_IMAGE_LOOKUPS]
    if not candidates:
        return articles
    async with httpx.AsyncClient(timeout=2, follow_redirects=False) as client:
        for article in candidates:
            if not reserve_lookup(store, feed):
                break
            url = "https://www.gov.uk/api/content" + urlsplit(str(article.url)).path
            try:
                chunks, length = [], 0
                async with client.stream("GET", url, headers={"Accept": "application/json"}) as response:
                    response.raise_for_status()
                    async for chunk in response.aiter_bytes():
                        length += len(chunk)
                        if length > MAX_METADATA_BYTES:
                            raise ValueError("Image metadata exceeds size limit")
                        chunks.append(chunk)
                payload = json.loads(b"".join(chunks))
                if isinstance(payload, dict):
                    image = lead_image(payload)
                    if image:
                        article.image_url = HttpUrl(image)
            except (httpx.HTTPError, ValueError, TypeError):
                # Optional images must not discard otherwise valid headlines.
                continue
    return articles
