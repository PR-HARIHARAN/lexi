"""Configuration constants for Lexi's free live legal & government data tools."""

from __future__ import annotations

# Timeouts & limits
DEFAULT_TIMEOUT_SECONDS: float = 10.0
MAX_RESPONSE_BYTES: int = 2 * 1024 * 1024  # 2 MB
MAX_RETRIES: int = 2
RETRY_BACKOFF_SECONDS: float = 0.5
MAX_EXTRACTED_TEXT_CHARS: int = 6000

# In-memory TTL cache durations (seconds)
RSS_CACHE_TTL_SECONDS: int = 600       # 10 minutes
STATUTE_CACHE_TTL_SECONDS: int = 1800  # 30 minutes

# Strict HTTPS domain allowlist for direct HTTP fetches
ALLOWLISTED_DOMAINS: tuple[str, ...] = (
    "indiacode.ecourtsindia.com",
    "insightlaw.in",
    "rbi.org.in",
    "m.rbi.org.in",
    "sebi.gov.in",
)

# Domains considered official government / regulator sources
OFFICIAL_DOMAINS: tuple[str, ...] = (
    "gov.in",
    "nic.in",
    "rbi.org.in",
    "m.rbi.org.in",
    "sebi.gov.in",
)

# Primary & backup source URLs
INDIACODE_MIRROR_BASE_URL: str = "https://indiacode.ecourtsindia.com"
INSIGHTLAW_BASE_URL: str = "https://insightlaw.in"

RBI_RSS_URLS: tuple[str, ...] = (
    "https://rbi.org.in/notifications_rss.xml",
    "https://m.rbi.org.in/notifications_rss.xml",
    "https://rbi.org.in/pressreleases_rss.xml",
)

SEBI_RSS_URLS: tuple[str, ...] = (
    "https://www.sebi.gov.in/sebirss.xml",
)

# Official portals passed to TavilySearch fallback via include_domains
TAVILY_OFFICIAL_INCLUDE_DOMAINS: tuple[str, ...] = (
    "indiacode.nic.in",
    "egazette.gov.in",
    "sci.gov.in",
    "ecourts.gov.in",
    "judgments.ecourts.gov.in",
    "incometaxindia.gov.in",
    "cbic.gov.in",
    "cbic-gst.gov.in",
    "mca.gov.in",
    "sebi.gov.in",
    "rbi.org.in",
    "legislative.gov.in",
)

USER_AGENT: str = "LexiLegalAssistant/0.1 (+https://github.com/lexi)"

