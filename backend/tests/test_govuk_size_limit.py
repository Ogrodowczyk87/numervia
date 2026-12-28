import asyncio

import httpx
import pytest

from app.news.govuk import MAX_FEED_BYTES, fetch_govuk


def test_govuk_stream_stops_reading_after_size_limit():
    consumed = []

    class Stream(httpx.AsyncByteStream):
        async def __aiter__(self):
            consumed.append(1)
            yield b"x" * MAX_FEED_BYTES
            consumed.append(2)
            yield b"x"
            consumed.append(3)
            raise AssertionError("Must not keep reading an oversized feed")

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(
            lambda request: httpx.Response(200, stream=Stream())
        )) as client:
            with pytest.raises(ValueError, match="size limit"):
                await fetch_govuk(client, "overview")

    asyncio.run(run())
    assert consumed == [1, 2]
