"""Shared pytest helpers for Lexi tests."""

from __future__ import annotations

import httpx


def make_mock_client(handler) -> httpx.Client:
    """Create an httpx.Client backed by a MockTransport handler."""
    return httpx.Client(transport=httpx.MockTransport(handler))

