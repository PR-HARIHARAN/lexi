"""Unit tests for the shared multi-link failover chain runner."""

from __future__ import annotations

from agent.tools.fallback import FailoverStep, run_with_fallback_chain
from agent.tools.http_client import SafeFetchError
from agent.tools.schemas import ToolResultItem


def _item(url: str) -> ToolResultItem:
    return ToolResultItem(
        title="Sample",
        url=url,
        domain="rbi.org.in",
        snippet="Sample content",
        is_official_source=True,
    )


def test_advances_on_timeout_and_empty_then_succeeds():
    steps = [
        FailoverStep(
            url="https://link1.example",
            source_type="official_rss",
            fetcher=lambda: (_ for _ in ()).throw(SafeFetchError("timed out", category="timeout")),
        ),
        FailoverStep(
            url="https://link2.example",
            source_type="official_rss",
            fetcher=lambda: [],
        ),
        FailoverStep(
            url="https://link3.example",
            source_type="official_rss",
            fetcher=lambda: [_item("https://rbi.org.in/doc")],
            is_official_source=True,
        ),
    ]
    envelope = run_with_fallback_chain(tool_name="demo", query="q", steps=steps)
    assert envelope.status == "ok"
    assert envelope.used_fallback is True
    assert envelope.source_url_used == "https://link3.example"
    assert [a.status for a in envelope.attempted_sources] == ["timeout", "empty", "ok"]


def test_returns_error_when_all_steps_fail():
    steps = [
        FailoverStep(
            url="https://link1.example",
            source_type="official_rss",
            fetcher=lambda: (_ for _ in ()).throw(SafeFetchError("boom", category="error")),
        ),
    ]
    envelope = run_with_fallback_chain(tool_name="demo", query="q", steps=steps)
    assert envelope.status == "error"
    assert envelope.results == []
    assert envelope.error == "boom"

