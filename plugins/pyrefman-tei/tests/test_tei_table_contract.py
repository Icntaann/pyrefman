"""The TEI tables as agreed.

Frozen once from the source, so a row that changes there fails here. That is the
point: a table edit is a contract edit and must show up in the diff.
"""

from __future__ import annotations

from pyrefman_tei import ANALYTIC_TYPES, JOURNAL_TYPES


def test_the_analytic_types_are_the_agreed_set() -> None:
    assert sorted(ANALYTIC_TYPES) == [
        "article",
        "article-journal",
        "article-magazine",
        "article-newspaper",
        "chapter",
        "entry",
        "entry-dictionary",
        "entry-encyclopedia",
        "paper-conference",
        "post-weblog",
        "webpage",
    ]


def test_the_journal_types_are_the_agreed_set() -> None:
    assert sorted(JOURNAL_TYPES) == ["article-journal", "article-magazine", "article-newspaper"]
