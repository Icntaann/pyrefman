"""The Hayagriva tables as agreed.

Frozen once from the source, so a row that changes there fails here. That is the
point: a table edit is a contract edit and must show up in the diff.
"""

from __future__ import annotations

from pyrefman_hayagriva import (
    _ARTICLE_PARENTS,
    _CSL_TYPES,
    _EXPORT_FIELDS,
    _FIELDS,
    _PARENT_TYPES,
    _SERIALS,
    _TYPES,
)


def test_the_type_table_is_the_agreed_mapping() -> None:
    assert dict(_TYPES) == {
        "article": "article",
        "book": "book",
        "chapter": "chapter",
        "web": "webpage",
        "report": "report",
        "thesis": "thesis",
        "software": "software",
    }


def test_the_article_parent_table_is_the_agreed_mapping() -> None:
    assert dict(_ARTICLE_PARENTS) == {
        "periodical": "article-journal",
        "newspaper": "article-newspaper",
        "proceedings": "paper-conference",
        "conference": "paper-conference",
    }


def test_the_field_table_is_the_agreed_mapping() -> None:
    assert dict(_FIELDS) == {
        "note": "note",
        "location": "publisher-place",
        "edition": "edition",
        "volume": "volume",
        "issue": "issue",
        "publisher": "publisher",
    }


def test_the_serial_table_is_the_agreed_mapping() -> None:
    assert dict(_SERIALS) == {"doi": "DOI", "isbn": "ISBN", "issn": "ISSN"}


def test_the_export_type_table_is_the_agreed_mapping() -> None:
    assert dict(_CSL_TYPES) == {
        "article": "Article",
        "article-journal": "Article",
        "article-magazine": "Article",
        "article-newspaper": "Article",
        "paper-conference": "Article",
        "review": "Article",
        "review-book": "Article",
        "book": "Book",
        "collection": "Book",
        "chapter": "Chapter",
        "entry": "Chapter",
        "entry-dictionary": "Chapter",
        "entry-encyclopedia": "Chapter",
        "webpage": "Web",
        "post": "Web",
        "post-weblog": "Web",
        "report": "Report",
        "thesis": "Thesis",
        "software": "Software",
        "misc": "Misc",
    }


def test_the_parent_type_table_is_the_agreed_mapping() -> None:
    assert dict(_PARENT_TYPES) == {
        "article-journal": "Periodical",
        "article-magazine": "Periodical",
        "article-newspaper": "Newspaper",
        "review": "Periodical",
        "review-book": "Periodical",
        "paper-conference": "Proceedings",
        "chapter": "Book",
        "entry": "Book",
        "entry-dictionary": "Book",
        "entry-encyclopedia": "Book",
    }


def test_the_export_field_table_is_the_agreed_mapping() -> None:
    assert [list(pair) for pair in _EXPORT_FIELDS] == [
        ["note", "note"],
        ["publisher-place", "location"],
        ["edition", "edition"],
        ["volume", "volume"],
        ["issue", "issue"],
    ]


def test_no_hayagriva_name_serves_two_csl_fields() -> None:
    names = [*_FIELDS, *_SERIALS]
    assert len(names) == len(set(names))
