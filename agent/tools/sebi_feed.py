"""Tool for fetching live SEBI circulars, press releases, and regulatory orders."""

from __future__ import annotations

from typing import Any, Callable

from langchain_core.tools import tool

from agent.tools.config import RSS_CACHE_TTL_SECONDS, SEBI_RSS_URLS
from agent.tools.fallback import FailoverStep, build_tavily_fallback_fetcher, run_with_fallback_chain
from agent.tools.http_client import SafeHTTPClient, default_http_client
from agent.tools.rss_parser import parse_rss_items
from agent.tools.schemas import ToolEnvelope, ToolResultItem


def fetch_sebi_circulars(
    query: str = "",
    *,
    max_results: int = 8,
    http_client: SafeHTTPClient | None = None,
    tavily_factory: Callable[..., Any] | None = None,
) -> ToolEnvelope:
    """Query SEBI official RSS feed with failover to SEBI-scoped Tavily search."""
    client = http_client or default_http_client
    bounded_max = max(1, min(max_results, 20))

    steps: list[FailoverStep] = []
    for feed_url in SEBI_RSS_URLS:

        def _make_fetcher(url: str = feed_url) -> list[ToolResultItem]:
            xml_text, _ = client.fetch_text(
                url,
                cache_ttl=RSS_CACHE_TTL_SECONDS,
                accept="application/rss+xml, application/xml, text/xml",
            )
            return parse_rss_items(xml_text, query=query, max_results=bounded_max, category="circular")

        steps.append(
            FailoverStep(
                url=feed_url,
                source_type="official_rss",
                fetcher=_make_fetcher,
                is_official_source=True,
            )
        )

    fallback_query = f"SEBI circular {query}".strip() if query else "latest SEBI circulars orders"
    steps.append(
        FailoverStep(
            url="tavily:sebi.gov.in",
            source_type="web_fallback",
            fetcher=build_tavily_fallback_fetcher(
                fallback_query,
                include_domains=("sebi.gov.in",),
                max_results=min(bounded_max, 5),
                category="circular",
                search_tool_factory=tavily_factory,
            ),
            is_official_source=False,
        )
    )

    return run_with_fallback_chain(
        tool_name="get_sebi_circulars",
        query=query,
        steps=steps,
    )


@tool
def get_sebi_circulars(query: str = "", max_results: int = 8) -> dict[str, Any]:
    """Fetch live Securities and Exchange Board of India (SEBI) circulars, press releases, and orders.

    Use this for securities law, stock market rules, IPOs, mutual funds, LODR, and insider trading compliance.
    Automatically fails over from the official SEBI RSS feed to SEBI-scoped web search.
    """
    return fetch_sebi_circulars(query=query, max_results=max_results).to_json_dict()

