"""Recorded Open Library answers, loaded without touching the live service."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def load(name: str) -> Any:
    """The recorded JSON body stored under ``name``.

    Parameters
    ----------
    name : str
        A file in ``tests/fixtures``.

    Returns
    -------
    Any
        The parsed body, exactly as Open Library answered it.
    """
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def recorded(
    record: str = "ol-9780262033848.json", error: Exception | None = None
) -> Callable[[str], Any]:
    """A ``fetch`` that answers with one recorded body, or raises ``error``.

    Parameters
    ----------
    record : str, default: "ol-9780262033848.json"
        The fixture to answer with.
    error : Exception, optional
        Raised instead of answering, for the failure paths.

    Returns
    -------
    callable
        Takes a URL and returns the parsed body.
    """

    def fetch(url: str) -> Any:
        if error is not None:
            raise error
        return load(record)

    return fetch
