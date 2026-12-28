"""Handlers wire saved state and credentials without real external calls."""

import importlib
import traceback
from datetime import UTC, datetime
from unittest.mock import AsyncMock, Mock

import pytest


@pytest.mark.parametrize("kind", ["news", "videos"])
@pytest.mark.parametrize("case", ["ok", "late", "configuration", "credential", "job"])
def test_refresh_handlers(monkeypatch, kind, case):
    module = importlib.import_module(f"app.{kind}.refresh_handler")
    now = datetime(2026, 12, 25, 6, 10 if case == "late" else 1, tzinfo=UTC)
    monkeypatch.setattr(module, "current_time", lambda: now)
    for name, value in {
        "CONTENT_STATE_BACKEND": "s3", "CONTENT_STATE_BUCKET": "test-bucket",
        "NEWS_STATE_KEY": "news/state.json", "VIDEOS_STATE_KEY": "videos/state.json",
        "MARKETAUX_PARAMETER": "/numervia/providers/marketaux",
        "CURRENTS_PARAMETER": "/numervia/providers/currents",
        "YOUTUBE_PARAMETER": "/numervia/providers/youtube",
    }.items():
        monkeypatch.setenv(name, value)
    if case == "configuration":
        monkeypatch.delenv("CONTENT_STATE_BUCKET")
    credential = Mock(return_value="example-provider-value")
    if case == "credential":
        credential.side_effect = RuntimeError("private-error-detail")
    if kind == "videos":
        monkeypatch.setattr(module, "read_provider_credential", credential)
    client = Mock()
    monkeypatch.setattr(module, "get_s3_client", client)
    fetch = AsyncMock(return_value=[])
    monkeypatch.setattr(module, "fetch_live", fetch)

    async def run(event, store, fetcher, *, clock):
        if case == "job":
            raise RuntimeError("private-error-detail")
        if kind == "news":
            await fetcher("govuk", "overview")
        else:
            await fetcher("Finance")
        return {"status": "completed", "results": []}

    monkeypatch.setattr(module, "run_news_job" if kind == "news" else "run_video_job", run)
    event = {"time": "2026-12-25T06:00:00Z"}
    if case in {"configuration", "job"} or case == "credential" and kind == "videos":
        with pytest.raises(RuntimeError) as caught:
            module.handler(event, None)
        assert "private-error-detail" not in "".join(traceback.format_exception(caught.value))
        fetch.assert_not_awaited()
    else:
        result = module.handler(event, None)
        assert result["status"] == ("skipped" if case == "late" else "completed")
        if case == "late":
            credential.assert_not_called()
            client.assert_not_called()
        else:
            fetch.assert_awaited_once()
            if kind == "videos":
                assert "example-provider-value" in fetch.call_args.args
            else:
                credential.assert_not_called()
                fetch.assert_awaited_once_with("govuk", "overview")
