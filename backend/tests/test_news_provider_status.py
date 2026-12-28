import asyncio

import httpx
import pytest

from app.news.refresh import fetch_live


@pytest.mark.parametrize("status", [301, 401, 402, 403, 429, 500])
def test_govuk_provider_status(govuk_provider, provider_response, status):
    govuk_provider.return_value = provider_response({}, status)
    with pytest.raises(httpx.HTTPStatusError):
        asyncio.run(fetch_live("govuk", "overview"))
    govuk_provider.assert_called_once()
