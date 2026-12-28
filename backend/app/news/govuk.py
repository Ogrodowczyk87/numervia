"""Fetch bounded public GOV.UK Atom metadata; no bodies, images or credentials."""

import re
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from urllib.parse import urlsplit

import httpx

from app.news.providers import Feed, NewsArticle

ATOM = "{http://www.w3.org/2005/Atom}"
MAX_FEED_BYTES = 1024 * 1024
FEED_URLS = {
    "overview": "https://www.gov.uk/government/organisations/hm-treasury.atom",
    "housing": "https://www.gov.uk/government/organisations/ministry-of-housing-communities-local-government.atom",
}
SOURCES = {"overview": "HM Treasury", "housing": "Ministry of Housing, Communities and Local Government"}


def parse_govuk(payload: bytes, feed: Feed) -> list[NewsArticle]:
    if feed not in FEED_URLS or len(payload) > MAX_FEED_BYTES:
        raise ValueError("Invalid GOV.UK feed")
    text = payload.decode("utf-8")
    if "\x00" in text or re.search(r"<!\s*(?:DOCTYPE|ENTITY)\b", text, re.IGNORECASE):
        raise ValueError("XML declarations are not allowed")
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        raise ValueError("Invalid GOV.UK Atom document") from None
    if root.tag != ATOM + "feed":
        raise ValueError("Expected an Atom feed")
    articles = []
    seen = set()
    for entry in root.findall(ATOM + "entry"):
        title = (entry.findtext(ATOM + "title") or "").strip()
        link = next((element.get("href", "") for element in entry.findall(ATOM + "link")
                     if element.get("rel", "alternate") == "alternate"), "")
        url = urlsplit(link)
        if (not title or len(title) > 1000 or url.scheme != "https"
                or url.hostname != "www.gov.uk" or url.username or url.password
                or url.port not in (None, 443) or link in seen):
            continue
        date = entry.findtext(ATOM + "published") or entry.findtext(ATOM + "updated")
        if not date:
            raise ValueError("Missing GOV.UK timestamp")
        published = datetime.fromisoformat(date)
        if published.tzinfo is None or published.utcoffset() is None:
            raise ValueError("GOV.UK timestamp must include a timezone")
        articles.append(NewsArticle(
            provider="govuk", title=title, url=link, source=SOURCES[feed],
            published_at=published.astimezone(UTC).isoformat(), image_url=None,
        ))
        seen.add(link)
        if len(articles) == 12:
            break
    return articles


async def fetch_govuk(client: httpx.AsyncClient, feed: Feed) -> list[NewsArticle]:
    if feed not in FEED_URLS:
        raise ValueError("Unknown GOV.UK feed")
    chunks = []
    size = 0
    async with client.stream("GET", FEED_URLS[feed], headers={
        "Accept": "application/atom+xml",
        "User-Agent": "Numervia/1.0 (public financial updates)",
    }) as response:
        response.raise_for_status()
        async for chunk in response.aiter_bytes():
            size += len(chunk)
            if size > MAX_FEED_BYTES:
                raise ValueError("GOV.UK feed exceeds size limit")
            chunks.append(chunk)
    return parse_govuk(b"".join(chunks), feed)
