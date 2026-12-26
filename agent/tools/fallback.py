"""Multi-link failover chain runner and scoped TavilySearch fallback."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Callable

from langchain_tavily import TavilySearch

from agent.tools.config import TAVILY_OFFICIAL_INCLUDE_DOMAINS
from agent.tools.http_client import SafeFetchError
from agent.tools.schemas import (
    AttemptedSource,
    ToolEnvelope,
    ToolResultItem,
    extract_domain,
    is_official_url,
)

logger = logging.getLogger("lexi.tools.fallback")


@dataclass(frozen=True)
class FailoverStep:
    """One candidate source in a tool's ordered failover chain."""

    url: str
    source_type: str
    fetcher: Callable[[], list[ToolResultItem]]
    is_official_source: bool = False


def run_with_fallback_chain(
    *,
    tool_name: str,
    query: str,
    steps: list[FailoverStep],
) -> ToolEnvelope:
    """Execute ``steps`` in order until one returns non-empty results.

    Automatically advances to the next link when a step raises a rate-limit
    (429), timeout, HTTP/parse error, or returns zero matching items.
    """
    attempted: list[AttemptedSource] = []
    last_error: str | None = None

    for idx, step in enumerate(steps):
        try:
            items = step.fetcher()
        except SafeFetchError as exc:
            status = exc.category if exc.category in {"rate_limited", "timeout"} else "error"
            attempted.append(AttemptedSource(url=step.url, status=status, reason=str(exc)))
            last_error = str(exc)
            logger.warning(
                "failover_step_failed tool=%s url=%s status=%s reason=%s",
                tool_name,
                step.url,
                status,
                exc,
            )
            continue
        except Exception as exc:
            attempted.append(AttemptedSource(url=step.url, status="error", reason=str(exc)))
            last_error = str(exc)
            logger.warning(
                "failover_step_error tool=%s url=%s error=%s",
                tool_name,
                step.url,
                exc,
            )
            continue

        if not items:
            attempted.append(
                AttemptedSource(url=step.url, status="empty", reason="No matching items returned.")
            )
            logger.info("failover_step_empty tool=%s url=%s", tool_name, step.url)
            continue

        attempted.append(AttemptedSource(url=step.url, status="ok", reason=None))
        return ToolEnvelope(
            tool=tool_name,
            status="ok",
            query=query,
            source_type=step.source_type,
            source_url_used=step.url,
            is_official_source=step.is_official_source,
            used_fallback=idx > 0,
            attempted_sources=attempted,
            results=items,
            error=None,
        )

    final_status = "error" if last_error and all(a.status != "empty" for a in attempted) else "empty"
    return ToolEnvelope(
        tool=tool_name,
        status=final_status,
        query=query,
        source_type="none",
        source_url_used=None,
        is_official_source=False,
        used_fallback=len(steps) > 1,
        attempted_sources=attempted,
        results=[],
        error=last_error,
    )


def _normalize_tavily_output(raw: Any, *, category: str) -> list[ToolResultItem]:
    entries: list[dict[str, Any]] = []
    if isinstance(raw, dict) and isinstance(raw.get("results"), list):
        entries = [e for e in raw["results"] if isinstance(e, dict)]
    elif isinstance(raw, list):
        entries = [e for e in raw if isinstance(e, dict)]

    items: list[ToolResultItem] = []
    for entry in entries:
        url = str(entry.get("url") or "").strip()
        if not url:
            continue
        title = str(entry.get("title") or extract_domain(url) or "Search Result").strip()
        snippet = str(entry.get("content") or entry.get("snippet") or "").strip()
        items.append(
            ToolResultItem(
                title=title,
                url=url,
                domain=extract_domain(url),
                snippet=snippet[:1200],
                category=category,
                published=entry.get("published_date"),
                is_official_source=is_official_url(url),
            )
        )
    return items


def build_tavily_fallback_fetcher(
    query: str,
    *,
    include_domains: tuple[str, ...] = TAVILY_OFFICIAL_INCLUDE_DOMAINS,
    max_results: int = 5,
    category: str = "web_fallback",
    search_tool_factory: Callable[..., Any] | None = None,
) -> Callable[[], list[ToolResultItem]]:
    """Create a failover step callable backed by TavilySearch scoped to official domains."""

    def _fetch() -> list[ToolResultItem]:
        factory = search_tool_factory or TavilySearch
        search = factory(
            max_results=max_results,
            include_domains=list(include_domains),
        )
        raw = search.invoke({"query": query})
        return _normalize_tavily_output(raw, category=category)

    return _fetch

