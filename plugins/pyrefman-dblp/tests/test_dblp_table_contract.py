"""The DBLP publication-element table as agreed.

Frozen once from the source, so a row that changes there fails here. That is the point:
a table edit is a contract edit and must show up in the diff.
"""

from __future__ import annotations

from pyrefman_dblp import DEFAULT_TYPE, TYPE_MAP


def test_the_type_table_is_the_agreed_mapping() -> None:
    assert dict(TYPE_MAP) == {
        "article": "article-journal",
        "book": "book",
        "data": "dataset",
        "incollection": "chapter",
        "inproceedings": "paper-conference",
        "mastersthesis": "thesis",
        "phdthesis": "thesis",
        "proceedings": "book",
        "series": "book",
    }


def test_an_unknown_element_is_an_article() -> None:
    assert DEFAULT_TYPE == "article"
