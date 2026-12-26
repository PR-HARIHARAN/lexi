# Architecture — How It Works

## High-Level Flow

```mermaid
flowchart LR
    U[User Query] --> FE[frontend/src/Chat.tsx]
    FE -->|POST /chat SSE| BE[backend/main.py]
    BE --> AG[agent/main.py<br/>qwen2.5:7b]
    AG --> REG[agent/tools/__init__.py]

    REG --> T1[lookup_indian_statute]
    REG --> T2[get_rbi_notifications]
    REG --> T3[get_sebi_circulars]
    REG --> T4[TavilySearch fallback]

    T1 & T2 & T3 --> FC[fallback.py<br/>run_with_fallback_chain]
    FC --> HC[http_client.py<br/>SafeHTTPClient + TTLCache]
    BE -.->|tool_start / tool_end SSE| FE
```

## Standardized Tool Envelope (`agent/tools/schemas.py`)

Every custom tool returns a consistent JSON dict (`ToolEnvelope`):

```json
{
  "tool": "get_rbi_notifications",
  "status": "ok",
  "query": "digital lending",
  "source_type": "official_rss",
  "source_url_used": "https://rbi.org.in/notifications_rss.xml",
  "is_official_source": true,
  "used_fallback": false,
  "attempted_sources": [
    { "url": "https://rbi.org.in/notifications_rss.xml", "status": "ok", "reason": null }
  ],
  "fetched_at": "2026-12-26T08:30:00Z",
  "results": [
    {
      "title": "...",
      "url": "https://rbi.org.in/...",
      "domain": "rbi.org.in",
      "snippet": "...",
      "category": "circular",
      "published": "...",
      "is_official_source": true
    }
  ],
  "error": null
}
```

## Safety & Reliability (`agent/tools/http_client.py`)

- **HTTPS-only:** Rejects `http://`, `file://`, `ftp://`, etc.
- **Domain Allowlist:** Only fetches hosts listed in `ALLOWLISTED_DOMAINS` (`indiacode.ecourtsindia.com`, `insightlaw.in`, `rbi.org.in`, `m.rbi.org.in`, `sebi.gov.in`).
- **SSRF Guard:** Blocks `localhost`, private, loopback, link-local, multicast, reserved, and unspecified IPs—both literal and DNS-resolved.
- **Redirect Validation:** `follow_redirects=False`; validates each `Location` target against the allowlist (max 3 hops).
- **Size & Timeout Caps:** `10s` timeout, `2 MB` max body size.
- **Retries & Caching:** Max 2 retries on `429` / `502` / `503` / `504` / timeouts; in-memory TTL cache (10 min RSS, 30 min statutes).

## Multi-Link Failover (`agent/tools/fallback.py`)

`run_with_fallback_chain(...)` runs ordered `FailoverStep` entries:
1. On `SafeFetchError` (`rate_limited`, `timeout`, `error`), any exception, or empty results → logs the attempt in `attempted_sources` and moves to the next link.
2. On the first non-empty result → returns `status: "ok"`, `source_url_used`, `is_official_source`, and `used_fallback: idx > 0`.
3. If every link fails → returns a structured `status: "error"` or `"empty"` envelope without crashing the agent loop.

