"""Tool for looking up Indian Acts, sections, and IPC/BNS mappings via free live sources."""

from __future__ import annotations

import json
from typing import Any, Callable
from urllib.parse import quote_plus

from bs4 import BeautifulSoup
from langchain_core.tools import tool

from agent.tools.config import (
    INDIACODE_MIRROR_BASE_URL,
    INSIGHTLAW_BASE_URL,
    MAX_EXTRACTED_TEXT_CHARS,
    STATUTE_CACHE_TTL_SECONDS,
    TAVILY_OFFICIAL_INCLUDE_DOMAINS,
)
from agent.tools.fallback import FailoverStep, build_tavily_fallback_fetcher, run_with_fallback_chain
from agent.tools.http_client import SafeHTTPClient, default_http_client
from agent.tools.schemas import ToolEnvelope, ToolResultItem, extract_domain, is_official_url


def _parse_statute_payload(
    raw_text: str,
    *,
    source_url: str,
    default_title: str,
    max_results: int,
) -> list[ToolResultItem]:
    stripped = raw_text.strip()
    if not stripped:
        return []

    # Try JSON first
    if stripped.startswith("{") or stripped.startswith("["):
        try:
            data = json.loads(stripped)
        except json.JSONDecodeError:
            data = None
        if data is not None:
            return _items_from_json(data, source_url=source_url, default_title=default_title, max_results=max_results)

    # Otherwise parse HTML/text cleanly
    soup = BeautifulSoup(stripped, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()
    title = soup.title.string.strip() if soup.title and soup.title.string else default_title
    text = " ".join(soup.get_text(separator=" ").split())
    if len(text) < 40:
        return []
    return [
        ToolResultItem(
            title=title[:200],
            url=source_url,
            domain=extract_domain(source_url),
            snippet=text[:MAX_EXTRACTED_TEXT_CHARS],
            category="statute",
            is_official_source=is_official_url(source_url),
        )
    ]


def _items_from_json(
    data: Any,
    *,
    source_url: str,
    default_title: str,
    max_results: int,
) -> list[ToolResultItem]:
    records: list[dict[str, Any]] = []
    if isinstance(data, list):
        records = [r for r in data if isinstance(r, dict)]
    elif isinstance(data, dict):
        for key in ("results", "data", "items", "sections", "acts"):
            candidate = data.get(key)
            if isinstance(candidate, list):
                records = [r for r in candidate if isinstance(r, dict)]
                break
        if not records:
            records = [data]

    items: list[ToolResultItem] = []
    for rec in records[:max_results]:
        url = str(rec.get("url") or rec.get("link") or source_url).strip()
        title = str(
            rec.get("title")
            or rec.get("name")
            or rec.get("section_title")
            or rec.get("act_name")
            or default_title
        ).strip()
        snippet_parts = [
            str(rec.get(k)).strip()
            for k in ("content", "text", "description", "summary", "section_text", "snippet")
            if rec.get(k)
        ]
        snippet = " — ".join(snippet_parts) or json.dumps(rec)[:1200]
        if not snippet.strip():
            continue
        items.append(
            ToolResultItem(
                title=title[:200],
                url=url,
                domain=extract_domain(url),
                snippet=snippet[:MAX_EXTRACTED_TEXT_CHARS],
                category="statute",
                is_official_source=is_official_url(url),
            )
        )
    return items


def fetch_indian_statute(
    query: str,
    *,
    max_results: int = 5,
    http_client: SafeHTTPClient | None = None,
    tavily_factory: Callable[..., Any] | None = None,
) -> ToolEnvelope:
    """Look up Indian statutes using IndiaCode mirror -> InsightLaw -> official-scoped Tavily."""
    client = http_client or default_http_client
    bounded_max = max(1, min(max_results, 10))
    encoded = quote_plus(query.strip())

    mirror_url = f"{INDIACODE_MIRROR_BASE_URL}/search?q={encoded}"
    insight_url = f"{INSIGHTLAW_BASE_URL}/api/search?q={encoded}"

    def _fetch_mirror() -> list[ToolResultItem]:
        body, final_url = client.fetch_text(
            mirror_url,
            cache_ttl=STATUTE_CACHE_TTL_SECONDS,
            accept="application/json, text/markdown, text/html;q=0.8",
        )
        return _parse_statute_payload(
            body,
            source_url=final_url,
            default_title=f"IndiaCode Mirror: {query}",
            max_results=bounded_max,
        )

    def _fetch_insight() -> list[ToolResultItem]:
        body, final_url = client.fetch_text(
            insight_url,
            cache_ttl=STATUTE_CACHE_TTL_SECONDS,
            accept="application/json, text/html;q=0.8",
        )
        return _parse_statute_payload(
            body,
            source_url=final_url,
            default_title=f"InsightLaw: {query}",
            max_results=bounded_max,
        )

    steps = [
        FailoverStep(
            url=mirror_url,
            source_type="statute_mirror",
            fetcher=_fetch_mirror,
            is_official_source=False,
        ),
        FailoverStep(
            url=insight_url,
            source_type="community_api",
            fetcher=_fetch_insight,
            is_official_source=False,
        ),
        FailoverStep(
            url="tavily:official_indian_law",
            source_type="web_fallback",
            fetcher=build_tavily_fallback_fetcher(
                f"{query} India act section",
                include_domains=TAVILY_OFFICIAL_INCLUDE_DOMAINS,
                max_results=bounded_max,
                category="statute",
                search_tool_factory=tavily_factory,
            ),
            is_official_source=False,
        ),
    ]

    return run_with_fallback_chain(
        tool_name="lookup_indian_statute",
        query=query,
        steps=steps,
    )


@tool
def lookup_indian_statute(query: str, max_results: int = 5) -> dict[str, Any]:
    """Look up Indian Central/State Acts, legal sections, and IPC/BNS, CrPC/BNSS, Evidence/BSA mappings.

    Tries free statute mirrors (indiacode.ecourtsindia.com -> insightlaw.in) and falls back to
    official-domain web search if needed. Note: cross-verify critical text against the official Gazette of India.
    """
    return fetch_indian_statute(query=query, max_results=max_results).to_json_dict()

