"""Unit tests for SafeHTTPClient allowlisting, SSRF protection, retries, and TTL cache."""

from __future__ import annotations

import httpx
import pytest

from agent.tools.http_client import SafeFetchError, SafeHTTPClient, validate_url
from tests.conftest import make_mock_client


class TestURLValidation:
    def test_allows_valid_allowlisted_https_url(self):
        url = "https://rbi.org.in/notifications_rss.xml"
        assert validate_url(url, resolve_dns=False) == url

    def test_allows_subdomain_of_allowlisted_domain(self):
        url = "https://www.sebi.gov.in/sebirss.xml"
        assert validate_url(url, resolve_dns=False) == url

    @pytest.mark.parametrize(
        "bad_url",
        [
            "http://rbi.org.in/notifications_rss.xml",
            "file:///etc/passwd",
            "ftp://rbi.org.in/file",
            "https://localhost/secret",
            "https://127.0.0.1/admin",
            "https://169.254.169.254/latest/meta-data",
            "https://10.0.0.1/internal",
            "https://192.168.1.1/router",
            "https://evil.example.com/phishing",
        ],
    )
    def test_blocks_unsafe_or_non_allowlisted_urls(self, bad_url: str):
        with pytest.raises(SafeFetchError):
            validate_url(bad_url, resolve_dns=False)


class TestSafeHTTPClient:
    def test_returns_text_and_uses_ttl_cache(self):
        calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            return httpx.Response(200, text="<rss/>")

        client = SafeHTTPClient(
            resolve_dns=False,
            backoff_seconds=0.0,
            client_factory=lambda: make_mock_client(handler),
        )
        first, _ = client.fetch_text("https://rbi.org.in/notifications_rss.xml", cache_ttl=60)
        second, _ = client.fetch_text("https://rbi.org.in/notifications_rss.xml", cache_ttl=60)
        assert first == "<rss/>"
        assert second == "<rss/>"
        assert calls == 1

    def test_blocks_redirect_to_non_allowlisted_host(self):
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(302, headers={"location": "https://evil.example.com/steal"})

        client = SafeHTTPClient(
            resolve_dns=False,
            backoff_seconds=0.0,
            client_factory=lambda: make_mock_client(handler),
        )
        with pytest.raises(SafeFetchError, match="allowlist"):
            client.fetch_text("https://rbi.org.in/notifications_rss.xml")

    def test_retries_and_reports_rate_limited_on_429(self):
        calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            return httpx.Response(429, text="Too many requests")

        client = SafeHTTPClient(
            resolve_dns=False,
            max_retries=2,
            backoff_seconds=0.0,
            client_factory=lambda: make_mock_client(handler),
        )
        with pytest.raises(SafeFetchError) as exc_info:
            client.fetch_text("https://rbi.org.in/notifications_rss.xml")
        assert exc_info.value.category == "rate_limited"
        assert exc_info.value.status_code == 429
        assert calls == 3

    def test_rejects_oversized_response(self):
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, text="x" * 200)

        client = SafeHTTPClient(
            resolve_dns=False,
            max_bytes=50,
            backoff_seconds=0.0,
            client_factory=lambda: make_mock_client(handler),
        )
        with pytest.raises(SafeFetchError, match="max size"):
            client.fetch_text("https://rbi.org.in/notifications_rss.xml")

