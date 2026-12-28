"""Registry of Lexi's free live legal & government data tools."""

from __future__ import annotations

import os
from typing import Any

from langchain_tavily import TavilySearch

from agent.tools.config import (
    INDIACODE_MIRROR_BASE_URL,
    INSIGHTLAW_BASE_URL,
    RBI_RSS_URLS,
    SEBI_RSS_URLS,
)
from agent.tools.rbi_feed import get_rbi_notifications
from agent.tools.sebi_feed import get_sebi_circulars
from agent.tools.statutes import lookup_indian_statute

CORE_TOOLS: list[Any] = [
    lookup_indian_statute,
    get_rbi_notifications,
    get_sebi_circulars,
]


def get_all_tools() -> list[Any]:
    """Return all registered tools, adding TavilySearch when TAVILY_API_KEY is configured."""
    tools = list(CORE_TOOLS)
    if os.getenv("TAVILY_API_KEY"):
        tools.append(TavilySearch())
    return tools


ALL_TOOLS: list[Any] = get_all_tools()

TOOL_METADATA: list[dict[str, Any]] = [
    {
        "name": "lookup_indian_statute",
        "label": "Indian Statutes & Sections",
        "description": "Looks up Central/State Acts, sections, and IPC/BNS/CrPC/BNSS/Evidence/BSA mappings.",
        "is_official_source": False,
        "requires_api_key": False,
        "failover_chain": [
            INDIACODE_MIRROR_BASE_URL,
            INSIGHTLAW_BASE_URL,
            "tavily:official_indian_law",
        ],
    },
    {
        "name": "get_rbi_notifications",
        "label": "RBI Notifications & Circulars",
        "description": "Fetches live Reserve Bank of India notifications, Master Directions, circulars, and press releases.",
        "is_official_source": True,
        "requires_api_key": False,
        "failover_chain": [*RBI_RSS_URLS, "tavily:rbi.org.in"],
    },
    {
        "name": "get_sebi_circulars",
        "label": "SEBI Circulars & Orders",
        "description": "Fetches live SEBI circulars, press releases, and regulatory orders.",
        "is_official_source": True,
        "requires_api_key": False,
        "failover_chain": [*SEBI_RSS_URLS, "tavily:sebi.gov.in"],
    },
    {
        "name": "tavily_search",
        "label": "Web Search Fallback",
        "description": "General web search fallback for tax/GST, eGazette, court judgments, and other topics.",
        "is_official_source": False,
        "requires_api_key": True,
        "env_key": "TAVILY_API_KEY",
        "failover_chain": [],
    },
]

__all__ = [
    "ALL_TOOLS",
    "CORE_TOOLS",
    "TOOL_METADATA",
    "get_all_tools",
    "get_rbi_notifications",
    "get_sebi_circulars",
    "lookup_indian_statute",
]
