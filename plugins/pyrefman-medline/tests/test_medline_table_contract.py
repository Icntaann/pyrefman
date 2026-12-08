"""The MEDLINE tables as agreed.

Frozen once from the source, so a row that changes there fails here. That is the point: a
table edit is a contract edit and must show up in the diff.
"""

from __future__ import annotations

from pyrefman_medline import _FIELDS, _KNOWN_TAGS, _MONTHS, _PUBLICATION_TYPES


def test_the_field_table_is_the_agreed_mapping() -> None:
    assert dict(_FIELDS) == {
        "TI": "title",
        "AB": "abstract",
        "JT": "container-title",
        "TA": "container-title-short",
        "VI": "volume",
        "IP": "issue",
        "PG": "page",
    }


def test_the_publication_type_table_is_the_agreed_mapping() -> None:
    assert dict(_PUBLICATION_TYPES) == {"book": "book", "technical report": "report"}


def test_the_month_table_is_the_agreed_mapping() -> None:
    assert dict(_MONTHS) == {
        "jan": 1,
        "feb": 2,
        "mar": 3,
        "apr": 4,
        "may": 5,
        "jun": 6,
        "jul": 7,
        "aug": 8,
        "sep": 9,
        "oct": 10,
        "nov": 11,
        "dec": 12,
    }


def test_the_known_tags_are_the_agreed_set() -> None:
    assert sorted(_KNOWN_TAGS) == [
        "AB",
        "AID",
        "AU",
        "DP",
        "FAU",
        "IP",
        "JT",
        "LID",
        "PG",
        "PMID",
        "PT",
        "SO",
        "TA",
        "TI",
        "VI",
    ]
