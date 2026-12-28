"""Unit tests for RBI and SEBI official RSS tools and failover chains."""

from __future__ import annotations

import httpx

from agent.tools.http_client import SafeHTTPClient
from agent.tools.rbi_feed import fetch_rbi_notifications
from agent.tools.sebi_feed import fetch_sebi_circulars
from tests.conftest import make_mock_client

SAMPLE_RBI_RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>RBI Notifications</title>
    <item>
      <title>Guidelines on Digital Lending</title>
      <link>https://rbi.org.in/scripts/NotificationUser.aspx?Id=12345</link>
      <description>&lt;p&gt;Updated norms for digital lending apps and REs.&lt;/p&gt;</description>
      <pubDate>Thu, 20 Nov 2026 10:00:00 +0530</pubDate>
    </item>
    <item>
      <title>Master Direction on KYC</title>
      <link>https://rbi.org.in/scripts/BS_ViewMasDirections.aspx?id=11566</link>
      <description>Consolidated KYC requirements.</description>
    </item>
  </channel>
</rss>
"""

SAMPLE_SEBI_RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>SEBI Circulars</title>
    <item>
      <title>LODR Disclosure Framework</title>
      <link>https://www.sebi.gov.in/legal/circulars/nov-2026/lodr.html</link>
      <description>Revised continuous disclosure rules for listed entities.</description>
    </item>
  </channel>
</rss>
"""


class _FakeTavily:
    def __init__(self, **kwargs):
        self.kwargs = kwargs

    def invoke(self, payload):
        return {
            "results": [
                {
                    "title": "SEBI Circular Fallback",
                    "url": "https://www.sebi.gov.in/legal/circulars/fallback.html",
                    "content": "Fallback result from SEBI domain.",
                }
            ]
        }


def test_rbi_primary_rss_ignores_generic_query_words():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=SAMPLE_RBI_RSS)

    client = SafeHTTPClient(
        resolve_dns=False,
        max_retries=0,
        client_factory=lambda: make_mock_client(handler),
    )
    envelope = fetch_rbi_notifications("latest RBI notifications", http_client=client, tavily_factory=_FakeTavily)
    assert envelope.status == "ok"
    assert envelope.is_official_source is True
    assert envelope.used_fallback is False
    assert len(envelope.results) == 2


def test_rbi_primary_rss_filters_by_query():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=SAMPLE_RBI_RSS)

    client = SafeHTTPClient(
        resolve_dns=False,
        max_retries=0,
        client_factory=lambda: make_mock_client(handler),
    )
    envelope = fetch_rbi_notifications("digital lending", http_client=client, tavily_factory=_FakeTavily)
    assert envelope.status == "ok"
    assert envelope.is_official_source is True
    assert envelope.used_fallback is False
    assert len(envelope.results) == 1
    assert "Digital Lending" in envelope.results[0].title
    assert "<p>" not in envelope.results[0].snippet


def test_rbi_failover_to_mobile_mirror_on_429():
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.startswith("https://rbi.org.in/notifications_rss.xml"):
            return httpx.Response(429, text="Rate limited")
        if url.startswith("https://m.rbi.org.in/notifications_rss.xml"):
            return httpx.Response(200, text=SAMPLE_RBI_RSS)
        return httpx.Response(500)

    client = SafeHTTPClient(
        resolve_dns=False,
        max_retries=0,
        backoff_seconds=0.0,
        client_factory=lambda: make_mock_client(handler),
    )
    envelope = fetch_rbi_notifications("KYC", http_client=client, tavily_factory=_FakeTavily)
    assert envelope.status == "ok"
    assert envelope.is_official_source is True
    assert envelope.used_fallback is True
    assert envelope.source_url_used == "https://m.rbi.org.in/notifications_rss.xml"
    assert [a.status for a in envelope.attempted_sources] == ["rate_limited", "ok"]


def test_sebi_primary_rss_success():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=SAMPLE_SEBI_RSS)

    client = SafeHTTPClient(
        resolve_dns=False,
        max_retries=0,
        client_factory=lambda: make_mock_client(handler),
    )
    envelope = fetch_sebi_circulars("LODR", http_client=client, tavily_factory=_FakeTavily)
    assert envelope.status == "ok"
    assert envelope.is_official_source is True
    assert envelope.used_fallback is False
    assert envelope.results[0].is_official_source is True


def test_sebi_failover_to_tavily_on_malformed_xml():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<rss><broken>")

    client = SafeHTTPClient(
        resolve_dns=False,
        max_retries=0,
        backoff_seconds=0.0,
        client_factory=lambda: make_mock_client(handler),
    )
    envelope = fetch_sebi_circulars("LODR", http_client=client, tavily_factory=_FakeTavily)
    assert envelope.status == "ok"
    assert envelope.used_fallback is True
    assert envelope.source_url_used == "tavily:sebi.gov.in"
    assert [a.status for a in envelope.attempted_sources] == ["error", "ok"]

