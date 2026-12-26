# Integration Map — Where Everything Connects

| File | Connects To | Responsibility |
| --- | --- | --- |
| `agent/tools/config.py` | All `agent/tools/*` modules | Timeouts, cache TTLs, domain allowlists, RSS URLs, official Tavily `include_domains` |
| `agent/tools/schemas.py` | Tools, `fallback.py`, `tests/` | `ToolEnvelope`, `ToolResultItem`, `AttemptedSource`, `is_official_url()` |
| `agent/tools/http_client.py` | `statutes.py`, `rbi_feed.py`, `sebi_feed.py` | `SafeHTTPClient`, `validate_url()`, `TTLCache`, `SafeFetchError` |
| `agent/tools/rss_parser.py` | `rbi_feed.py`, `sebi_feed.py` | Parses RSS/Atom XML into `ToolResultItem` list with HTML stripping, generic-word stripping, & topic keyword filtering |
| `agent/tools/fallback.py` | `statutes.py`, `rbi_feed.py`, `sebi_feed.py` | `run_with_fallback_chain()` + official-domain scoped `TavilySearch` fallback |
| `agent/tools/statutes.py` | `agent/tools/__init__.py` | `lookup_indian_statute` (`indiacode.ecourtsindia.com` → `insightlaw.in` → Tavily) |
| `agent/tools/rbi_feed.py` | `agent/tools/__init__.py` | `get_rbi_notifications` (3 RBI RSS links → Tavily `rbi.org.in`) |
| `agent/tools/sebi_feed.py` | `agent/tools/__init__.py` | `get_sebi_circulars` (SEBI RSS → Tavily `sebi.gov.in`) |
| `agent/tools/__init__.py` | `agent/main.py`, `backend/main.py` | Exports `CORE_TOOLS`, `get_all_tools()` (lazy `TavilySearch` when `TAVILY_API_KEY` is set), `ALL_TOOLS`, and `TOOL_METADATA` |
| `agent/main.py` | `backend/main.py` | Creates LangChain agent with `ALL_TOOLS` and tool-routing system prompt |
| `backend/main.py` | `frontend/src/Chat.tsx` | Exposes `GET /tools` and `POST /chat` SSE with normalized `tool_end` JSON |
| `frontend/src/Chat.tsx` | User browser | Renders user messages directly, falls back to plain Markdown when JSON parsing fails, extracts trailing `Follow Up Questions:` into clickable buttons, shows tool loading labels, `Official` / `Fallback used` badges, and expandable source cards |
| `tests/government_data_tools/` | `pytest` | Mocked unit tests covering HTTP safety, failover, tools, registry, and backend |
| `docs/government-data-tools/` | Developers & reviewers | Feature documentation (`free-sources.md`, `README.md`, `architecture.md`, `integration-map.md`, `testing-guide.md`) |

## Environment Variables

- **No new API keys required** for `lookup_indian_statute`, `get_rbi_notifications`, or `get_sebi_circulars`.
- Only the existing `TAVILY_API_KEY` in `.env` is used for the final fallback / general web search.

