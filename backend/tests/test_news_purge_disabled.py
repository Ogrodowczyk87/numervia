from datetime import UTC, datetime

from app.news.demo import demo_articles
from app.news.policy import clear_unapproved_snapshots
from app.news.state import Attempt, NewsSnapshot, NewsState, StoredFeed


def test_purge_removes_only_unapproved_snapshots_and_preserves_limits():
    from datetime import timedelta

    now = datetime(2026, 12, 28, 12, tzinfo=UTC)
    state = NewsState(mode="live")
    for provider in ["marketaux", "currents", "govuk"]:
        state.feeds[f"{provider}:overview"] = StoredFeed(
            snapshot=NewsSnapshot(articles=demo_articles(provider, "overview", now),
                fetched_at=now, fresh_until=now + timedelta(hours=6), serve_until=now + timedelta(hours=24)),
            last_attempt_slot=now, next_attempt_at=now + timedelta(hours=6), reservation_id=provider)
        state.providers[provider].attempts.append(Attempt(id=provider, provider=provider,
            feed="overview", at=now, slot=now))
    before = {key: value.model_dump() for key, value in state.providers.items()}
    assert clear_unapproved_snapshots(state) == 2
    assert state.feeds["currents:overview"].snapshot is None
    assert state.feeds["marketaux:overview"].snapshot is None
    assert state.feeds["govuk:overview"].snapshot is not None
    assert {key: value.model_dump() for key, value in state.providers.items()} == before
    assert all(record.reservation_id and record.next_attempt_at for record in state.feeds.values())
    assert clear_unapproved_snapshots(state) == 0
