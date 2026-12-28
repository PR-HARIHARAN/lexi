"""Unit tests for tool registry and backend /tools & SSE normalization."""

from __future__ import annotations

import asyncio

from langchain_core.messages import ToolMessage

from agent.tools import CORE_TOOLS, TOOL_METADATA, get_all_tools
from agent.tools.schemas import is_official_url
from backend.main import list_tools, normalize_tool_output


def test_registry_contains_expected_tools(monkeypatch):
    meta_names = {m["name"] for m in TOOL_METADATA}
    assert {"lookup_indian_statute", "get_rbi_notifications", "get_sebi_circulars", "tavily_search"} == meta_names
    assert len(CORE_TOOLS) == 3

    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    assert len(get_all_tools()) == 3

    monkeypatch.setenv("TAVILY_API_KEY", "test-key")
    assert len(get_all_tools()) == 4


def test_official_url_detection():
    assert is_official_url("https://rbi.org.in/notifications_rss.xml") is True
    assert is_official_url("https://www.sebi.gov.in/sebirss.xml") is True
    assert is_official_url("https://www.indiacode.nic.in/handle/1") is True
    assert is_official_url("https://indiacode.ecourtsindia.com/bns/103") is False
    assert is_official_url("https://insightlaw.in/api/search") is False


def test_backend_list_tools_returns_metadata():
    payload = asyncio.run(list_tools())
    assert "tools" in payload
    assert len(payload["tools"]) == 4
    by_name = {t["name"]: t for t in payload["tools"]}
    assert by_name["get_rbi_notifications"]["configured"] is True
    assert by_name["get_rbi_notifications"]["is_official_source"] is True
    assert by_name["lookup_indian_statute"]["is_official_source"] is False


def test_normalize_tool_output_parses_tool_message_json():
    msg = ToolMessage(content='{"status": "ok", "results": []}', tool_call_id="1")
    assert normalize_tool_output(msg) == {"status": "ok", "results": []}
