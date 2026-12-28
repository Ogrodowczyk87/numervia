from datetime import UTC, datetime, timedelta

import pytest

from app.news.govuk_images import reserve_lookup
from app.news.refresh import LIMITS
from app.news.state import Attempt, NewsState
from app.news.store import FileNewsStore


@pytest.mark.parametrize('case', ['available', 'exhausted', 'blocked', 'future', 'demo'])
def test_image_lookup_honours_shared_budget_and_preserves_history(tmp_path, case):
    now = datetime.now(UTC)
    state = NewsState(mode='demo' if case == 'demo' else 'live')
    budget = state.providers['govuk']
    count = LIMITS['govuk'] if case == 'exhausted' else 1
    for index in range(count):
        at = now + timedelta(hours=1) if case == 'future' else now - timedelta(minutes=1)
        budget.attempts.append(Attempt(id=f'existing-{index}', provider='govuk', feed='overview', at=at,
                                      slot=at.replace(hour=at.hour // 6 * 6, minute=0, second=0, microsecond=0)))
    if case == 'blocked':
        budget.provider_blocked_until = now + timedelta(hours=1)
    store = FileNewsStore(tmp_path / 'state.json')
    store.initialize(state)
    before = [a.id for a in budget.attempts]
    assert reserve_lookup(store, 'housing') is (case == 'available')
    after = store.read().providers['govuk'].attempts
    assert [a.id for a in after[:count]] == before
    assert len(after) == count + (case == 'available')
