"""The Crossref tables as agreed.

Frozen once from the source, so a row that changes there fails here. That is the
point: a table edit is a contract edit and must show up in the diff.
"""

from __future__ import annotations

from pyrefman_crossref import DATE_FIELDS, LIST_FIELDS, PLAIN_FIELDS, TYPE_MAP


def test_the_type_table_is_the_agreed_mapping() -> None:
    assert dict(TYPE_MAP) == {
        "journal-article": "article-journal",
        "book-chapter": "chapter",
        "book-section": "chapter",
        "proceedings-article": "paper-conference",
        "book": "book",
        "monograph": "book",
        "edited-book": "book",
        "reference-book": "book",
        "report": "report",
        "dissertation": "thesis",
        "posted-content": "article",
        "dataset": "dataset",
        "peer-review": "article",
        "standard": "standard",
        "component": "article",
    }


def test_the_plain_fields_are_the_agreed_list() -> None:
    assert list(PLAIN_FIELDS) == ["DOI", "volume", "issue", "page", "publisher", "URL"]


def test_the_list_fields_are_the_agreed_list() -> None:
    assert list(LIST_FIELDS) == ["title", "container-title", "short-container-title", "ISSN"]


def test_the_date_fields_are_the_agreed_order() -> None:
    assert list(DATE_FIELDS) == [
        "issued",
        "published-print",
        "published-online",
        "published",
        "created",
    ]


def test_the_field_lists_are_disjoint() -> None:
    assert not (set(PLAIN_FIELDS) & set(LIST_FIELDS))
    assert not (set(PLAIN_FIELDS) & set(DATE_FIELDS))
    assert not (set(LIST_FIELDS) & set(DATE_FIELDS))
