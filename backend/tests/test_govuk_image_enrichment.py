import asyncio
from datetime import UTC, datetime

import httpx
import pytest

from app.news.govuk_images import enrich_images
from app.news.providers import NewsArticle
from app.news.state import NewsState
from app.news.store import FileNewsStore


@pytest.mark.parametrize('case', ['success', 'error', 'oversized', 'disabled'])
def test_govuk_image_reads_reserve_before_http_and_keep_headlines_on_errors(tmp_path, monkeypatch, case):
    store = FileNewsStore(tmp_path / 'state.json')
    state = NewsState(mode='live')
    state.providers['govuk'].provider_disabled = case == 'disabled'
    store.initialize(state)
    seen = []
    image = 'https://assets.publishing.service.gov.uk/media/example/photo.jpg'

    def respond(request):
        assert len(store.read().providers['govuk'].attempts) == 1
        assert str(request.url) == 'https://www.gov.uk/api/content/government/news/example'
        assert not request.headers.get('authorization')
        seen.append(request)
        if case == 'error':
            return httpx.Response(503)
        if case == 'oversized':
            return httpx.Response(200, content=b'x' * (1024 * 1024 + 1))
        return httpx.Response(200, json={'details': {'images': [
            {'type': 'lead', 'caption': None, 'sources': {'s630': image}},
        ]}})

    original = httpx.AsyncClient
    monkeypatch.setattr('app.news.govuk_images.httpx.AsyncClient', lambda **kwargs: original(
        transport=httpx.MockTransport(respond), **kwargs,
    ))
    article = NewsArticle(title='Example', url='https://www.gov.uk/government/news/example',
                          source='HM Treasury', published_at=datetime.now(UTC).isoformat(), provider='govuk')
    result = asyncio.run(enrich_images(store, [article], 'overview'))
    assert result[0].title == 'Example'
    assert str(result[0].image_url) == image if case == 'success' else result[0].image_url is None
    assert len(seen) == (0 if case == 'disabled' else 1)
