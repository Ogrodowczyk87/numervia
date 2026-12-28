import pytest

from app.news.govuk import MAX_FEED_BYTES, parse_govuk


@pytest.mark.parametrize("case", ["valid", "duplicate", "unsafe_url", "limit", "empty", "invalid_xml", "wrong_root", "doctype", "oversized", "no_date", "naive_date"])
def test_govuk_parser_bounds_and_validates_public_metadata(govuk_atom, case):
    entry = {"title": "Example public update", "url": "https://www.gov.uk/government/news/example", "updated": "2026-12-28T12:00:00+01:00"}
    entries = [entry]
    if case == "duplicate":
        entries *= 2
    elif case == "unsafe_url":
        entries = [{**entry, "url": value} for value in ["http://www.gov.uk/news", "https://attacker.example/news", "https://www.gov.uk.attacker.example/news", "https://user@www.gov.uk/news", "https://www.gov.uk:8443/news"]]
    elif case == "limit":
        entries = [{**entry, "url": f"https://www.gov.uk/news/{i}"} for i in range(30)]
    elif case == "empty":
        entries = []
    elif case == "no_date":
        entries = [{k: v for k, v in entry.items() if k != "updated"}]
    elif case == "naive_date":
        entries = [{**entry, "updated": "2026-12-28T12:00:00"}]
    payload = govuk_atom(entries)
    if case == "invalid_xml":
        payload = b"<not-closed"
    elif case == "wrong_root":
        payload = b"<html/>"
    elif case == "doctype":
        payload = b'<!DOCTYPE feed [<!ENTITY secret SYSTEM "file:///etc/passwd">]>' + payload
    elif case == "oversized":
        payload = b"x" * (MAX_FEED_BYTES + 1)
    if case in {"invalid_xml", "wrong_root", "doctype", "oversized", "no_date", "naive_date"}:
        with pytest.raises(ValueError):
            parse_govuk(payload, "overview")
    else:
        result = parse_govuk(payload, "overview")
        assert len(result) == (0 if case in {"unsafe_url", "empty"} else 12 if case == "limit" else 1)
        if result:
            assert result[0].published_at == "2026-12-28T11:00:00+00:00"
