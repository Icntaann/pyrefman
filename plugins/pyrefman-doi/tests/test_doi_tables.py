"""The DOI tables, exercised row by row.

Both agencies answer in the CSL-JSON view, but Crossref still names its type in
Crossref's vocabulary and the two disagree about which fields are present. The cases
go through ``to_csl``, the seam the resolver uses, with a record no larger than the
row needs.
"""

from __future__ import annotations

import pytest
from pyrefman_doi import (
    CSL_TYPES,
    DATE_FIELDS,
    LIST_FIELDS,
    NAME_FIELDS,
    NAME_KEYS,
    TEXT_FIELDS,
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


@pytest.mark.parametrize("agency,csl", sorted(KNOWN_TYPES.items()))
def test_a_known_agency_type_lands_on_its_csl_type(agency: str, csl: str) -> None:
    assert to_csl({"title": "X", "type": agency})["type"] == csl


@pytest.mark.parametrize("agency", sorted(TYPE_MAP))
def test_every_type_in_the_table_is_answered(agency: str) -> None:
    assert to_csl({"title": "X", "type": agency})["type"] == TYPE_MAP[agency]


@pytest.mark.parametrize("csl", sorted(CSL_TYPES))
def test_a_type_already_spelled_in_csl_is_left_alone(csl: str) -> None:
    assert to_csl({"title": "X", "type": csl})["type"] == csl


def test_an_unknown_or_absent_type_falls_back_to_article() -> None:
    assert to_csl({"title": "X", "type": "weird-new-thing"})["type"] == "article"
    assert to_csl({"title": "X"})["type"] == "article"


@pytest.mark.parametrize("name", TEXT_FIELDS)
def test_every_text_field_passes_through(name: str) -> None:
    assert to_csl({"title": "X", name: "value"})[name] == "value"


@pytest.mark.parametrize("name", TEXT_FIELDS)
def test_an_empty_or_odd_text_value_is_left_out(name: str) -> None:
    assert name not in to_csl({"title": "X", name: 42})


@pytest.mark.parametrize("name", LIST_FIELDS)
def test_every_list_field_takes_its_first_entry(name: str) -> None:
    fields = to_csl({"title": "X", name: ["1745-2473", "1745-2481"]})

    assert fields[name] == "1745-2473"


@pytest.mark.parametrize("name", NAME_FIELDS)
def test_every_name_field_lands_on_its_own_field(name: str) -> None:
    person = {"family": "Smith", "given": "Jane"}

    assert to_csl({"title": "X", name: [person]})[name] == [person]


@pytest.mark.parametrize("key", NAME_KEYS)
def test_every_name_key_is_kept(key: str) -> None:
    assert to_csl({"title": "X", "author": [{key: "value"}]})["author"] == [{key: "value"}]


@pytest.mark.parametrize("name", DATE_FIELDS)
def test_every_date_field_is_read(name: str) -> None:
    fields = to_csl({"title": "X", name: {"date-parts": [[2020, 5, 1]]}})

    assert fields["issued"] == {"date-parts": [[2020, 5, 1]]}


def test_the_first_date_present_wins() -> None:
    record = {
        "title": "X",
        DATE_FIELDS[0]: {"date-parts": [[2020]]},
        DATE_FIELDS[1]: {"date-parts": [[1999]]},
    }

    assert to_csl(record)["issued"] == {"date-parts": [[2020]]}
