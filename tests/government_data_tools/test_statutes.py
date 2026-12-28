"""Unit tests for IndiaCode mirror + InsightLaw statute lookup failover."""

from __future__ import annotations

import json

import httpx

from agent.tools.http_client import SafeHTTPClient
from agent.tools.statutes import fetch_indian_statute
from tests.conftest import make_mock_client


class _FakeTavily:
    def __init__(self, **kwargs):
        self.kwargs = kwargs

    def invoke(self, payload):
        return {
            "results": [
                {
                    "title": "Section 138 NI Act - India Code",
                    "url": "https://www.indiacode.nic.in/handle/123456789/2189",
                    "content": "Dishonour of cheque for insufficiency of funds.",
                }
            ]
        }


def test_statute_primary_json_success():
    def handler(request: httpx.Request) -> httpx.Response:
        if "indiacode.ecourtsindia.com" in str(request.url):
            return httpx.Response(
                200,
                text=json.dumps(
                    {
                        "results": [
                            {
                                "title": "BNS Section 103",
                                "url": "https://indiacode.ecourtsindia.com/bns/section-103",
                                "content": "Punishment for murder (replaces IPC 302).",
                            }
                        ]
                    }
                ),
            )
        return httpx.Response(500, text="Should not be called")

    client = SafeHTTPClient(
        resolve_dns=False,
        max_retries=0,
        client_factory=lambda: make_mock_client(handler),
    )
    envelope = fetch_indian_statute("BNS 103", http_client=client, tavily_factory=_FakeTavily)
    assert envelope.status == "ok"
    assert envelope.used_fallback is False
    assert envelope.is_official_source is False
    assert len(envelope.results) == 1
    assert "BNS Section 103" in envelope.results[0].title
    assert len(envelope.attempted_sources) == 1


def test_statute_failover_from_429_to_insightlaw():
    def handler(request: httpx.Request) -> httpx.Response:
        if "indiacode.ecourtsindia.com" in str(request.url):
            return httpx.Response(429, text="rate limited")
        if "insightlaw.in" in str(request.url):
            return httpx.Response(
                200,
                text=json.dumps(
                    {
                        "data": [
                            {
                                "title": "Article 21 - Constitution of India",
                                "url": "https://insightlaw.in/constitution/article-21",
                                "content": "Protection of life and personal liberty.",
                            }
                        ]
                    }
                ),
            )
        return httpx.Response(404)

    client = SafeHTTPClient(
        resolve_dns=False,
        max_retries=0,
        backoff_seconds=0.0,
        client_factory=lambda: make_mock_client(handler),
    )
    envelope = fetch_indian_statute("Article 21", http_client=client, tavily_factory=_FakeTavily)
    assert envelope.status == "ok"
    assert envelope.used_fallback is True
    assert "insightlaw.in" in (envelope.source_url_used or "")
    assert [a.status for a in envelope.attempted_sources] == ["rate_limited", "ok"]


def test_statute_failover_all_the_way_to_tavily():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="unavailable")

    client = SafeHTTPClient(
        resolve_dns=False,
        max_retries=0,
        backoff_seconds=0.0,
        client_factory=lambda: make_mock_client(handler),
    )
    envelope = fetch_indian_statute("Section 138", http_client=client, tavily_factory=_FakeTavily)
    assert envelope.status == "ok"
    assert envelope.used_fallback is True
    assert envelope.source_url_used == "tavily:official_indian_law"
    assert envelope.results[0].is_official_source is True
    assert [a.status for a in envelope.attempted_sources] == ["error", "error", "ok"]

