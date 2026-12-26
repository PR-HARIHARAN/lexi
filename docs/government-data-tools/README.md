# Government & Legal Data Tool Calling — Overview

## What Was Built

On branch `feat/government-data-tool-calling`, Lexi was upgraded from a single generic web search (`TavilySearch`) to a modular, free, live legal and regulatory tool-calling system with:

1. **`lookup_indian_statute`** — Indian Acts, sections, and IPC↔BNS / CrPC↔BNSS / Evidence↔BSA mappings (`indiacode.ecourtsindia.com` → `insightlaw.in` → official-scoped Tavily).
2. **`get_rbi_notifications`** — Live official RBI notifications, Master Directions, circulars, and press releases (`rbi.org.in` → `m.rbi.org.in` → `pressreleases_rss.xml` → RBI-scoped Tavily).
3. **`get_sebi_circulars`** — Live official SEBI circulars, press releases, and orders (`sebi.gov.in` RSS → SEBI-scoped Tavily).
4. **Safe HTTP & Failover Layer** — HTTPS-only allowlisting, SSRF protection, redirect validation, `2 MB` size limit, transient retries, in-memory TTL cache, and ordered failover chains.
5. **Backend & Frontend Integration** — `GET /tools` endpoint, normalized SSE `tool_end` payloads, tool-specific loading indicators, and `Official` / `Fallback used` badges in chat.

## Why These Decisions Were Made

- **100% Free & Live:** No paid legal API subscription required; zero new API keys needed beyond the existing `TAVILY_API_KEY`.
- **Matches What Lexi Actually Needs:** `data.gov.in`, `API Setu`, and `NDAP/MoSPI` mostly provide statistical tables or KYC verification rather than statutes and circulars. RBI/SEBI RSS feeds + statute lookup directly serve legal Q&A.
- **Automatic Multi-Link Failover:** Public endpoints can rate-limit (`429`), time out, or return empty results. Each tool automatically tries the next link in its chain and records an audit trail (`attempted_sources`).
- **Transparent Official Status:** Every tool marks `is_official_source: true | false` so users and the LLM can distinguish official regulator feeds from independent mirrors.

## Verification Status

- **Automated tests:** `uv run pytest tests/government_data_tools -v` → **29 passed**.
- **Frontend:** `bunx tsc --noEmit` → **0 errors**; `bun run build` passes cleanly.
- **Live QA:** RBI RSS (`official=True`), SEBI RSS (`official=True`), IndiaCode mirror → InsightLaw automatic failover (`HTTP 403` handled cleanly), and Tavily official-domain fallback (`cbic-gst.gov.in`) all verified live.

## Known Limitation (Planned for Next Branch)

- **Multi-turn conversation memory** (e.g., replying *"tell about 1"* to refer to a previous list) is intentionally out of scope for this branch and will be implemented next on `feat/conversation-memory`.

## Documents in This Folder

- [free-sources.md](./free-sources.md) — Every free source URL, format, auth, and failover chain.
- [architecture.md](./architecture.md) — How requests, failover, safety checks, and JSON envelopes work.
- [integration-map.md](./integration-map.md) — Exact map of where every file, tool, API, and UI element connects.
- [testing-guide.md](./testing-guide.md) — Automated `pytest` commands and manual end-to-end smoke test queries.

