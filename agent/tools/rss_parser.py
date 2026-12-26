"""Lightweight RSS/Atom XML parser for official regulator feeds (RBI, SEBI)."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from bs4 import BeautifulSoup

from agent.tools.http_client import SafeFetchError
from agent.tools.schemas import ToolResultItem, extract_domain, is_official_url


def _strip_html(raw: str) -> str:
    if not raw:
        return ""
    if "<" not in raw:
        return " ".join(raw.split())
    soup = BeautifulSoup(raw, "html.parser")
    return " ".join(soup.get_text(separator=" ").split())


def _child_text(element: ET.Element, *tag_names: str) -> str:
    for child in element:
        local = child.tag.split("}", 1)[-1].lower()
        if local in tag_names:
            if child.text and child.text.strip():
                return child.text.strip()
            href = child.attrib.get("href")
            if href and local == "link":
                return href.strip()
    return ""


_GENERIC_RSS_TOKENS: frozenset[str] = frozenset(
    {
        "a", "about", "all", "an", "and", "any", "are", "circular", "circulars",
        "current", "direction", "directions", "for", "from", "get", "give", "in",
        "india", "indian", "is", "latest", "list", "master", "me", "new",
        "notification", "notifications", "of", "on", "order", "orders", "press",
        "rbi", "recent", "release", "releases", "rules", "sebi", "show", "tell",
        "the", "today", "update", "updates", "what",
    }
)


def parse_rss_items(
    xml_text: str,
    *,
    query: str = "",
    max_results: int = 8,
    category: str = "circular",
) -> list[ToolResultItem]:
    """Parse RSS 2.0 or Atom XML text into normalized ``ToolResultItem`` records."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise SafeFetchError(f"Malformed XML feed: {exc}", category="error") from exc

    raw_items: list[ToolResultItem] = []
    for elem in root.iter():
        local = elem.tag.split("}", 1)[-1].lower()
        if local not in {"item", "entry"}:
            continue

        title = _strip_html(_child_text(elem, "title"))
        link = _child_text(elem, "link", "id")
        description = _strip_html(_child_text(elem, "description", "summary", "content"))
        published = _child_text(elem, "pubdate", "published", "updated") or None

        if not title and not link:
            continue

        raw_items.append(
            ToolResultItem(
                title=title or link,
                url=link,
                domain=extract_domain(link),
                snippet=description[:1000],
                category=category,
                published=published,
                is_official_source=is_official_url(link),
            )
        )

    tokens = [
        tok.lower().strip("?,.:;!'\"")
        for tok in query.split()
    ]
    topic_tokens = [
        tok for tok in tokens if len(tok) >= 2 and tok not in _GENERIC_RSS_TOKENS
    ]
    if topic_tokens:
        matched = [
            item
            for item in raw_items
            if any(
                tok in item.title.lower() or tok in item.snippet.lower()
                for tok in topic_tokens
            )
        ]
        # Prefer exact/partial keyword matches; return empty if topic didn't match so failover can run
        return matched[:max_results]

    return raw_items[:max_results]

