"""Shared fixtures for the ISBN plugin's tests.

All sources are exercised from recorded responses; nothing here touches a network.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

FIXTURES = Path(__file__).parent / "fixtures"


def load(name: str) -> Any:
    """One recorded response, parsed from ``fixtures/``."""
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def fixed_fetch(responses: dict[str, Any]) -> Any:
    """A fetch that answers by URL substring and fails loudly on an unexpected call."""

    def fetch(url: str) -> Any:
        for needle, response in responses.items():
            if needle in url:
                if isinstance(response, Exception):
                    raise response
                return response
        raise AssertionError(f"unexpected URL {url}")

    return fetch
