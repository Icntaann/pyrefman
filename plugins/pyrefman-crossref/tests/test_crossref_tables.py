"""The Crossref tables, exercised row by row.

Crossref sends a ``message`` object; every table in this package says what one of its
members means in CSL. The cases go through ``to_csl``, the seam the resolver uses, with a
message no larger than the row needs. The literals are Crossref's own type vocabulary.
"""

from __future__ import annotations

import pytest
from pyrefman_crossref import (
    DATE_FIELDS,
    LIST_FIELDS,
    PLAIN_FIELDS,
    TYPE_MAP,
    to_csl,
)

KNOWN_TYPES = {
    "journal-article": "article-journal",
    "book-chapter": "chapter",
    "book": "book",
    "dissertation": "thesis",
    "dataset": "dataset",
    "posted-content": "article",
}


@pytest.mark.parametrize("crossref,csl", sorted(KNOWN_TYPES.items()))
def test_a_known_crossref_type_lands_on_its_csl_type(crossref: str, csl: str) -> None:
    assert to_csl({"type": crossref})["type"] == csl


@pytest.mark.parametrize("crossref", sorted(TYPE_MAP))
def test_every_type_in_the_table_is_answered(crossref: str) -> None:
    assert to_csl({"type": crossref})["type"] == TYPE_MAP[crossref]


def test_an_unknown_type_falls_back_to_article() -> None:
    assert to_csl({"type": "weird-new-thing"})["type"] == "article"
    assert to_csl({})["type"] == "article"


@pytest.mark.parametrize("name", PLAIN_FIELDS)
def test_every_plain_field_passes_through(name: str) -> None:
    assert to_csl({name: "value"})[name] == "value"


@pytest.mark.parametrize("name", LIST_FIELDS)
def test_every_list_field_takes_its_first_entry(name: str) -> None:
    assert to_csl({name: ["first", "second"]})[name] == "first"


@pytest.mark.parametrize("name", LIST_FIELDS + PLAIN_FIELDS)
def test_an_empty_or_odd_value_is_left_out(name: str) -> None:
    assert name not in to_csl({name: []})
    assert name not in to_csl({name: 42})


@pytest.mark.parametrize("name", DATE_FIELDS)
def test_every_date_field_is_read(name: str) -> None:
    fields = to_csl({name: {"date-parts": [[2020, 5, 1]]}})
    assert fields["issued"] == {"date-parts": [[2020, 5, 1]]}


def test_the_first_date_present_wins() -> None:
    message = {
        DATE_FIELDS[0]: {"date-parts": [[2020]]},
        DATE_FIELDS[1]: {"date-parts": [[1999]]},
    }
    assert to_csl(message)["issued"] == {"date-parts": [[2020]]}


def test_authors_win_over_editors() -> None:
    message = {
        "author": [{"family": "Smith", "given": "Jane"}],
        "editor": [{"family": "Doe", "given": "John"}],
    }
    assert to_csl(message)["author"] == [{"family": "Smith", "given": "Jane"}]
