"""A Pattern is one public concept: a format string or a callable (ADR-0005)."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from pyrefman.core.patterns import Pattern, PatternError, render


def test_pattern_is_the_public_type_alias() -> None:
    assert Pattern == str | Callable[..., str]


def test_an_unknown_field_names_the_available_fields() -> None:
    fields = {
        "id": "abc",
        "given": "Jane",
        "family": "Smith",
        "year": "2020",
        "key": "smith2020",
        "type": "article-journal",
    }

    with pytest.raises(PatternError, match="available: family, given, id, key, type, year"):
        render("{surname}", **fields)


def test_missing_fields_render_empty() -> None:
    assert render("{given}-{family}", given="", family="") == "-"
