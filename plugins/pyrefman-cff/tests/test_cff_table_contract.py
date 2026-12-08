"""The CFF tables as agreed.

Frozen once from the source, so a row that changes there fails here. That is the
point: a table edit is a contract edit and must show up in the diff.
"""

from __future__ import annotations

from pyrefman_cff import _CSL_TYPES, _FIELDS, _TYPES


def test_the_type_table_is_the_agreed_mapping() -> None:
    assert dict(_TYPES) == {
        "article": "article",
        "book": "book",
        "booklet": "pamphlet",
        "conference": "collection",
        "conference-paper": "paper-conference",
        "dataset": "dataset",
        "manual": "book",
        "misc": "misc",
        "pamphlet": "pamphlet",
        "preprint": "article",
        "proceedings": "collection",
        "report": "report",
        "software": "software",
        "thesis": "thesis",
        "unpublished": "manuscript",
    }


def test_the_export_type_table_is_the_agreed_mapping() -> None:
    assert dict(_CSL_TYPES) == {
        "article": "article",
        "article-journal": "article",
        "article-magazine": "article",
        "article-newspaper": "article",
        "book": "book",
        "collection": "conference",
        "dataset": "dataset",
        "manuscript": "unpublished",
        "misc": "misc",
        "pamphlet": "pamphlet",
        "paper-conference": "conference-paper",
        "report": "report",
        "software": "software",
        "thesis": "thesis",
    }


def test_the_field_table_is_the_agreed_mapping() -> None:
    assert dict(_FIELDS) == {
        "license": "license",
        "title": "title",
        "url": "URL",
        "version": "version",
    }
