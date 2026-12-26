# Testing Guide — Government & Legal Data Tools

## 1. Automated Unit Tests (No Network / No API Keys Needed)

Run the dedicated feature test suite:

```bash
uv run pytest tests/government_data_tools -v
```

Expected result: **29 passed**.

What is covered:
- `test_http_client.py` — Allowlist enforcement, HTTPS-only, SSRF blocking (`localhost`, private/link-local IPs), unsafe redirect blocking, `429` retry + `rate_limited` status, `max_bytes` limit, and TTL cache hits.
- `test_statutes.py` — Primary IndiaCode mirror JSON, `429` failover to `insightlaw.in`, and full failover to official-scoped `TavilySearch`.
- `test_rss_feeds.py` — RBI keyword filtering, generic filler-word stripping (`"latest RBI notifications"`), HTML stripping, `429` failover to `m.rbi.org.in`, SEBI official RSS parsing, and malformed XML failover to `TavilySearch`.
- `test_fallback.py` — Generic failover chain progression (`timeout` → `empty` → `ok`) and clean error handling when all steps fail.
- `test_registry_and_backend.py` — `CORE_TOOLS` / `get_all_tools()` lazy `TavilySearch` loading, `TOOL_METADATA` wiring, `is_official_url()` checks, `GET /tools` payload, and `ToolMessage` SSE normalization.

## 1b. Frontend Type Check & Build

```bash
cd frontend
bunx tsc --noEmit
bun run build
```

Expected result: `tsc` exits with `0` errors and `bun run build` outputs `dist/index.html`, JS, and CSS bundles.

## 2. Manual Backend Smoke Tests

Start the backend:

```bash
uv run uvicorn backend.main:app --reload
```

Check registered tools:

```bash
curl http://localhost:8000/tools
```

Test streaming queries via `POST /chat`:

1. **Statute lookup:** `{"query": "What is the BNS equivalent of IPC Section 302?"}`
2. **RBI circular:** `{"query": "Latest RBI notifications on digital lending"}`
3. **SEBI circular:** `{"query": "Recent SEBI circulars on LODR"}`
4. **Fallback / GST:** `{"query": "What documents are needed for GST registration in India?"}`

Verify in the SSE stream and React UI:
- `tool_start` shows the matching label (*Checking Indian Acts & sections...*, *Fetching RBI notifications & circulars...*, *Fetching SEBI circulars & orders...*, or *Searching the web...*).
- `tool_end` returns a normalized JSON envelope with `source_url_used`, `is_official_source`, `used_fallback`, and `attempted_sources`.
- UI shows **`Official`** badge on direct RBI/SEBI RSS results and **`Fallback used`** when failover occurred.

