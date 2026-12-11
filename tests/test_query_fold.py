"""The fold, the query value, and the text a record contributes to a search.

These are the values the scan and every later index share, so they are tested where they
live: the fold keeps a script apart while it drops accents, a query is an immutable value,
and the search text names a record the same way whether it is read or compared.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pyrefman import MatchAll, Query, Reference, ReferenceManager
from pyrefman.core.fields import search_text
from pyrefman.core.fold import FOLD_VERSION, fold
from pyrefman.core.ranking import matches, rank
from pyrefman.plugins import Registry

WIDGETS = {
    "title": "Über Größen",
    "author": [
        {"family": "Müller", "given": "Jürgen"},
        {"literal": "European Space Agency"},
    ],
    "DOI": "10.1000/über",
    "ISBN": "978-3-16-148410-0",
}


def library(tmp_path: Path) -> ReferenceManager:
    return ReferenceManager(tmp_path / "library", registry=Registry())


def stored(tmp_path: Path) -> tuple[ReferenceManager, Reference]:
    manager = library(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    (reference,) = manager.find("")
    return manager, reference


def test_the_fold_drops_case_and_accent() -> None:
    assert fold("MÜLLER") == "muller"
    assert fold("Müller") == "muller"
    assert fold("Straße") == "strasse"


def test_the_fold_collapses_whitespace_and_typographic_variants() -> None:
    assert fold("  On\n\tWidgets  ") == "on widgets"
    assert fold("ﬁle") == "file", "a ligature is a typographic variant of its letters"


def test_the_fold_keeps_a_script_apart() -> None:
    assert fold("か") != fold("が"), "a voicing mark is not a Latin accent"
    assert fold("か") == "か"


def test_the_fold_carries_a_version() -> None:
    assert FOLD_VERSION >= 1


def test_a_query_is_an_immutable_value() -> None:
    assert Query.from_text("") == MatchAll()
    assert Query.term("Müller") == Query.term("Müller")
    assert len({Query.term("müller"), Query.term("muller"), MatchAll()}) == 2


def test_a_term_needs_text_that_survives_the_fold() -> None:
    with pytest.raises(ValueError):
        Query.term("   ")


def test_the_search_text_carries_every_way_a_record_is_named(tmp_path: Path) -> None:
    manager, _ = stored(tmp_path)
    manager.rename("smith2020", "smith-widgets-2020")
    (reference,) = manager.find("")

    text = search_text(reference)

    for piece in (
        "smith-widgets-2020",
        "smith2020",
        "uber grossen",
        "muller",
        "jurgen",
        "european space agency",
        "jurgen muller",
        "10.1000/uber",
        "978-3-16-148410-0",
    ):
        assert piece in text, piece


def test_an_exact_key_ranks_before_a_title_hit(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add({"title": "Elsewhere"}, key="smith2020")
    manager.add({"title": "smith2020 reconsidered"}, key="title-mentions")
    by_key, by_title = manager.find("")

    query = Query.term("smith2020")

    ranked_by_key = rank(by_key, query)
    ranked_by_title = rank(by_title, query)
    assert ranked_by_key is not None
    assert ranked_by_title is not None
    assert ranked_by_key < ranked_by_title
    assert matches(by_key, query) is True
    assert matches(by_key, Query.term("absent")) is False
    assert matches(by_key, MatchAll()) is True
