"""Safe HTTPS client with domain allowlisting, SSRF guards, retries, and TTL cache."""

from __future__ import annotations

import ipaddress
import logging
import socket
import threading
import time
from dataclasses import dataclass
from typing import Callable
from urllib.parse import urljoin, urlparse

import httpx

from agent.tools.config import (
    ALLOWLISTED_DOMAINS,
    DEFAULT_TIMEOUT_SECONDS,
    MAX_RESPONSE_BYTES,
    MAX_RETRIES,
    RETRY_BACKOFF_SECONDS,
    USER_AGENT,
)

logger = logging.getLogger("lexi.tools.http")


class SafeFetchError(Exception):
    """Raised when a URL fails validation or cannot be fetched safely."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        category: str = "error",
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.category = category


def _is_forbidden_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def _host_matches_allowlist(host: str, allowlist: tuple[str, ...]) -> bool:
    normalized = host.lower().rstrip(".").removeprefix("www.")
    for allowed in allowlist:
        allowed_norm = allowed.lower().rstrip(".").removeprefix("www.")
        if normalized == allowed_norm or normalized.endswith(f".{allowed_norm}"):
            return True
    return False


def validate_url(
    url: str,
    allowlist: tuple[str, ...] = ALLOWLISTED_DOMAINS,
    *,
    resolve_dns: bool = True,
) -> str:
    """Validate that a URL is HTTPS, allowlisted, and does not target private IPs."""
    parsed = urlparse(url)
    if parsed.scheme.lower() != "https":
        raise SafeFetchError(f"Blocked non-HTTPS URL scheme: {parsed.scheme!r}", category="error")

    host = parsed.hostname
    if not host:
        raise SafeFetchError("URL is missing a hostname.", category="error")

    if host.lower() in {"localhost", "localhost.localdomain"}:
        raise SafeFetchError(f"Blocked localhost host: {host}", category="error")

    # Reject literal forbidden IP addresses immediately
    try:
        literal_ip = ipaddress.ip_address(host)
    except ValueError:
        literal_ip = None

    if literal_ip is not None:
        if _is_forbidden_ip(literal_ip):
            raise SafeFetchError(f"Blocked forbidden IP address: {host}", category="error")

    if not _host_matches_allowlist(host, allowlist):
        raise SafeFetchError(f"Domain not in allowlist: {host}", category="error")

    if resolve_dns and literal_ip is None:
        try:
            infos = socket.getaddrinfo(host, parsed.port or 443, type=socket.SOCK_STREAM)
        except socket.gaierror as exc:
            raise SafeFetchError(f"DNS resolution failed for {host}: {exc}", category="error") from exc
        for info in infos:
            addr_str = info[4][0]
            try:
                resolved_ip = ipaddress.ip_address(addr_str)
            except ValueError:
                continue
            if _is_forbidden_ip(resolved_ip):
                raise SafeFetchError(
                    f"Blocked DNS resolution to non-public IP {addr_str} for {host}",
                    category="error",
                )

    return url


@dataclass
class _CacheEntry:
    value: tuple[str, str]
    expires_at: float


class TTLCache:
    """Thread-safe in-memory TTL cache for fetched payloads."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._store: dict[str, _CacheEntry] = {}

    def get(self, key: str) -> tuple[str, str] | None:
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            if entry.expires_at <= now:
                self._store.pop(key, None)
                return None
            return entry.value

    def set(self, key: str, value: tuple[str, str], ttl_seconds: int) -> None:
        if ttl_seconds <= 0:
            return
        with self._lock:
            self._store[key] = _CacheEntry(value=value, expires_at=time.monotonic() + ttl_seconds)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()


class SafeHTTPClient:
    """Bounded, allowlisted HTTPS GET client with retries and TTL caching."""

    def __init__(
        self,
        *,
        allowlist: tuple[str, ...] = ALLOWLISTED_DOMAINS,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        max_bytes: int = MAX_RESPONSE_BYTES,
        max_retries: int = MAX_RETRIES,
        backoff_seconds: float = RETRY_BACKOFF_SECONDS,
        max_redirects: int = 3,
        resolve_dns: bool = True,
        client_factory: Callable[[], httpx.Client] | None = None,
        cache: TTLCache | None = None,
    ) -> None:
        self.allowlist = allowlist
        self.timeout = timeout
        self.max_bytes = max_bytes
        self.max_retries = max_retries
        self.backoff_seconds = backoff_seconds
        self.max_redirects = max_redirects
        self.resolve_dns = resolve_dns
        self._client_factory = client_factory
        self.cache = cache if cache is not None else TTLCache()

    def _make_client(self) -> httpx.Client:
        if self._client_factory is not None:
            return self._client_factory()
        return httpx.Client(
            timeout=self.timeout,
            follow_redirects=False,
            headers={"User-Agent": USER_AGENT},
        )

    def fetch_text(
        self,
        url: str,
        *,
        cache_ttl: int = 0,
        accept: str | None = None,
    ) -> tuple[str, str]:
        """Fetch an allowlisted HTTPS URL and return ``(text, final_url)``."""
        validate_url(url, self.allowlist, resolve_dns=self.resolve_dns)

        cache_key = f"{url}|{accept or ''}"
        if cache_ttl > 0:
            cached = self.cache.get(cache_key)
            if cached is not None:
                logger.debug("cache_hit url=%s", url)
                return cached

        start = time.monotonic()
        headers = {"Accept": accept} if accept else {}

        with self._make_client() as client:
            current_url = url
            redirects_followed = 0

            while True:
                response = self._get_with_retries(client, current_url, headers)

                if response.status_code in {301, 302, 303, 307, 308}:
                    location = response.headers.get("location")
                    if not location:
                        raise SafeFetchError(
                            f"Redirect without Location header from {current_url}",
                            status_code=response.status_code,
                        )
                    redirects_followed += 1
                    if redirects_followed > self.max_redirects:
                        raise SafeFetchError(
                            f"Exceeded max redirects ({self.max_redirects}) for {url}",
                            status_code=response.status_code,
                        )
                    next_url = urljoin(current_url, location)
                    validate_url(next_url, self.allowlist, resolve_dns=self.resolve_dns)
                    current_url = next_url
                    continue

                if response.status_code == 429:
                    raise SafeFetchError(
                        f"Rate limited (HTTP 429) by {current_url}",
                        status_code=429,
                        category="rate_limited",
                    )

                if response.status_code >= 400:
                    raise SafeFetchError(
                        f"HTTP {response.status_code} from {current_url}",
                        status_code=response.status_code,
                        category="error",
                    )

                raw = response.content
                if len(raw) > self.max_bytes:
                    raise SafeFetchError(
                        f"Response from {current_url} exceeded max size ({self.max_bytes} bytes)",
                        status_code=response.status_code,
                        category="error",
                    )

                encoding = response.encoding or "utf-8"
                text = raw.decode(encoding, errors="replace")
                result = (text, current_url)
                if cache_ttl > 0:
                    self.cache.set(cache_key, result, cache_ttl)

                elapsed_ms = int((time.monotonic() - start) * 1000)
                logger.info("fetch_ok url=%s status=%s ms=%d", current_url, response.status_code, elapsed_ms)
                return result

    def _get_with_retries(
        self,
        client: httpx.Client,
        url: str,
        headers: dict[str, str],
    ) -> httpx.Response:
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                response = client.get(url, headers=headers)
            except httpx.TimeoutException as exc:
                last_error = exc
                if attempt < self.max_retries:
                    time.sleep(self.backoff_seconds * (2**attempt))
                    continue
                raise SafeFetchError(f"Timeout fetching {url}", category="timeout") from exc
            except httpx.HTTPError as exc:
                last_error = exc
                if attempt < self.max_retries:
                    time.sleep(self.backoff_seconds * (2**attempt))
                    continue
                raise SafeFetchError(f"Network error fetching {url}: {exc}", category="error") from exc

            if response.status_code in {429, 502, 503, 504} and attempt < self.max_retries:
                time.sleep(self.backoff_seconds * (2**attempt))
                continue

            return response

        raise SafeFetchError(f"Failed to fetch {url}: {last_error}", category="error")


default_http_client = SafeHTTPClient()

