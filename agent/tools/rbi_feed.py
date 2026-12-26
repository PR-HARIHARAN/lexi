"""Tool for fetching live Reserve Bank of India (RBI) notifications & press releases."""

from __future__ import annotations

from typing import Any, Callable

from langchain_core.tools import tool

from agent.tools.config import RBI_RSS_URLS, RSS_CACHE_TTL_SECONDS
from agent.tools.fallback import FailoverStep, build_tavily_fallback_fetcher, run_with_fallback_chain
from agent.tools.http_client import SafeHTTPClient, default_http_client
from agent.tools.rss_parser import parse_rss_items
from agent.tools.schemas import ToolEnvelope, ToolResultItem


def fetch_rbi_notifications(
    query: str = "",
    *,
    max_results: int = 8,
    http_client: SafeHTTPClient | None = None,
    tavily_factory: Callable[..., Any] | None = None,
) -> ToolEnvelope:
    """Query RBI official RSS feeds with ordered failover to mirror and Tavily."""
    client = http_client or default_http_client
    bounded_max = max(1, min(max_results, 20))

    steps: list[FailoverStep] = []
    for feed_url in RBI_RSS_URLS:
        category = "press_release" if "pressreleases" in feed_url else "circular"

        def _make_fetcher(url: str = feed_url, cat: str = category) -> list[ToolResultItem]:
            xml_text, _ = client.fetch_text(
                url,
                cache_ttl=RSS_CACHE_TTL_SECONDS,
                accept="application/rss+xml, application/xml, text/xml",
            )
            return parse_rss_items(xml_text, query=query, max_results=bounded_max, category=cat)

        steps.append(
            FailoverStep(
                url=feed_url,
                source_type="official_rss",
                fetcher=_make_fetcher,
                is_official_source=True,
            )
        )

    fallback_query = f"RBI notification {query}".strip() if query else "latest RBI notifications circulars"
    steps.append(
        FailoverStep(
            url="tavily:rbi.org.in",
            source_type="web_fallback",
            fetcher=build_tavily_fallback_fetcher(
                fallback_query,
                include_domains=("rbi.org.in", "m.rbi.org.in"),
                max_results=min(bounded_max, 5),
                category="circular",
                search_tool_factory=tavily_factory,
            ),
            is_official_source=False,
        )
    )

    return run_with_fallback_chain(
        tool_name="get_rbi_notifications",
        query=query,
        steps=steps,
    )


@tool
def get_rbi_notifications(query: str = "", max_results: int = 8) -> dict[str, Any]:
    """Fetch live Reserve Bank of India (RBI) notifications, Master Directions, circulars, and press releases.

    Use this for banking law, lending rules, FEMA, KYC, NBFC, payment systems, and RBI circulars.
    Automatically fails over across official RBI RSS feeds and then RBI-scoped web search.
    """
    return fetch_rbi_notifications(query=query, max_results=max_results).to_json_dict()

