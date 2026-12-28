"""Explicitly approved sources for shared live news caching."""

# Currents Free forbids this cache. Marketaux remains on hold pending confirmation.
LIVE_PROVIDERS = frozenset({"govuk"})
LIVE_FEEDS = ("govuk:overview", "govuk:housing")


def require_live_provider(provider: str) -> None:
    if provider not in LIVE_PROVIDERS:
        raise ValueError("This news provider is disabled for shared live caching")


def clear_unapproved_snapshots(state) -> int:
    """Remove content only; preserve all reservations, cooldowns and budgets."""
    removed = 0
    for key, record in state.feeds.items():
        if key.split(":")[0] not in LIVE_PROVIDERS and record.snapshot is not None:
            record.snapshot = None
            removed += 1
    return removed
