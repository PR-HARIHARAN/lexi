"""Standardized Pydantic envelopes shared by all Lexi legal data tools."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from urllib.parse import urlparse

from pydantic import BaseModel, Field

from agent.tools.config import OFFICIAL_DOMAINS


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def extract_domain(url: str) -> str:
    try:
        host = urlparse(url).hostname or ""
        return host.lower().removeprefix("www.")
    except Exception:
        return ""


def is_official_url(url: str | None) -> bool:
    if not url:
        return False
    host = extract_domain(url)
    if not host:
        return False
    return any(host == d or host.endswith(f".{d}") for d in OFFICIAL_DOMAINS)


class AttemptedSource(BaseModel):
    url: str = Field(description="Endpoint or source identifier attempted.")
    status: Literal["ok", "empty", "rate_limited", "timeout", "error"] = Field(
        description="Outcome of attempting this source."
    )
    reason: str | None = Field(
        default=None, description="Short explanation if the attempt did not succeed."
    )


class ToolResultItem(BaseModel):
    title: str = Field(description="Title or heading of the statute, circular, or page.")
    url: str = Field(description="Direct URL to the source.")
    domain: str = Field(description="Normalized hostname of the source.")
    snippet: str = Field(description="Extracted relevant text or summary.")
    category: str = Field(default="general", description="e.g. statute, circular, press_release, web")
    published: str | None = Field(default=None, description="Publication date if available.")
    is_official_source: bool = Field(
        default=False,
        description="True if URL belongs to an official Indian government or regulator domain.",
    )


class ToolEnvelope(BaseModel):
    tool: str = Field(description="Registered tool name.")
    status: Literal["ok", "empty", "error"] = Field(description="Overall execution status.")
    query: str = Field(description="Query executed by the tool.")
    source_type: str = Field(
        description="Category of source: official_rss, statute_mirror, community_api, web_fallback."
    )
    source_url_used: str | None = Field(
        default=None, description="The URL or source identifier that produced the results."
    )
    is_official_source: bool = Field(
        default=False,
        description="True if the primary winning source is an official government/regulator portal.",
    )
    used_fallback: bool = Field(
        default=False,
        description="True if Link 1 failed or returned empty and a backup/fallback source was used.",
    )
    attempted_sources: list[AttemptedSource] = Field(
        default_factory=list,
        description="Ordered audit trail of every link tried in the failover chain.",
    )
    fetched_at: str = Field(default_factory=utc_now_iso)
    results: list[ToolResultItem] = Field(default_factory=list)
    error: str | None = Field(default=None)

    def to_json_dict(self) -> dict[str, Any]:
        return self.model_dump()

