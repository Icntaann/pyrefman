"""The DOI tables as agreed.

Frozen once from the source, so a row that changes there fails here. That is the
point: a table edit is a contract edit and must show up in the diff.
"""

from __future__ import annotations

from pyrefman_doi import (
    CSL_TYPES,
    DATE_FIELDS,
    LIST_FIELDS,
    NAME_FIELDS,
    NAME_KEYS,
    TEXT_FIELDS,
    TYPE_MAP,
)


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


def test_the_text_fields_are_the_agreed_list() -> None:
    assert list(TEXT_FIELDS) == [
        "title",
        "container-title",
        "container-title-short",
        "publisher",
        "volume",
        "issue",
        "page",
        "language",
        "URL",
    ]


def test_the_date_fields_are_the_agreed_order() -> None:
    assert list(DATE_FIELDS) == ["issued", "published-print", "published-online", "published"]


def test_the_list_fields_are_the_agreed_order() -> None:
    assert list(LIST_FIELDS) == ["ISSN", "ISBN"]


def test_the_name_fields_are_the_agreed_order() -> None:
    assert list(NAME_FIELDS) == ["author", "editor", "translator"]


def test_the_name_keys_are_the_agreed_set() -> None:
    assert list(NAME_KEYS) == [
        "family",
        "given",
        "literal",
        "suffix",
        "particle",
        "non-dropping-particle",
        "dropping-particle",
    ]


def test_the_csl_types_are_the_agreed_set() -> None:
    assert CSL_TYPES == frozenset(
        {
            "article",
            "article-journal",
            "article-magazine",
            "article-newspaper",
            "bill",
            "book",
            "broadcast",
            "chapter",
            "classic",
            "collection",
            "dataset",
            "document",
            "entry",
            "entry-dictionary",
            "entry-encyclopedia",
            "event",
            "figure",
            "graphic",
            "hearing",
            "interview",
            "legal_case",
            "legislation",
            "manuscript",
            "map",
            "motion_picture",
            "musical_score",
            "pamphlet",
            "paper-conference",
            "patent",
            "performance",
            "periodical",
            "personal_communication",
            "post",
            "post-weblog",
            "regulation",
            "report",
            "review",
            "review-book",
            "software",
            "song",
            "speech",
            "standard",
            "thesis",
            "treaty",
            "webpage",
        }
    )
