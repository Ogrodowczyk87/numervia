import asyncio
import json
from datetime import UTC, datetime
from unittest.mock import AsyncMock

from app.news.demo import demo_articles
from app.news.policy import clear_unapproved_snapshots
from app.news.refresh import refresh_feed
from app.news.state import Attempt, NewsState
from app.news.store import FileNewsStore


def test_new_source_preserves_legacy_ledgers_and_purge_never_resets_attempts(tmp_path):
    now = datetime(2026, 12, 28, 12, tzinfo=UTC)
    state = NewsState(mode="live")
    for provider in ["marketaux", "currents"]:
        state.providers[provider].attempts.append(Attempt(
            id=f"old-{provider}", provider=provider, feed="overview", at=now, slot=now))
        state.providers[provider].provider_disabled = True
    data = json.loads(state.model_dump_json())
    data["providers"].pop("govuk")
    path = tmp_path / "legacy.json"
    path.write_text(json.dumps(data))
    store = FileNewsStore(path)
    before = {key: value.model_dump() for key, value in store.read().providers.items()}
    fetch = AsyncMock(return_value=demo_articles("govuk", "overview", now))
    result = asyncio.run(refresh_feed(store, "govuk:overview", now, now, fetch, mode="live"))
    assert result.status == "updated"
    for key in ["marketaux", "currents"]:
        assert store.read().providers[key].model_dump() == before[key]
    assert len(store.read().providers["govuk"].attempts) == 1
    snapshot = store.read().feeds["govuk:overview"].snapshot
    store.update(clear_unapproved_snapshots)
    assert store.read().feeds["govuk:overview"].snapshot == snapshot
    for key in ["marketaux", "currents"]:
        assert store.read().providers[key].model_dump() == before[key]
