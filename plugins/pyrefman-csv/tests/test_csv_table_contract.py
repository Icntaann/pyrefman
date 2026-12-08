"""The CSV column list as agreed.

Frozen once from the source, so a row that changes there fails here. That is the
point: a table edit is a contract edit and must show up in the diff.
"""

from __future__ import annotations

from pyrefman_csv import COLUMNS


def test_the_columns_are_the_agreed_list() -> None:
    assert list(COLUMNS) == [
        "citation-key",
        "type",
        "title",
        "author",
        "year",
        "container-title",
        "publisher",
        "volume",
        "issue",
        "page",
        "DOI",
        "URL",
        "id",
    ]


def test_the_columns_are_unique() -> None:
    assert len(COLUMNS) == len(set(COLUMNS))
