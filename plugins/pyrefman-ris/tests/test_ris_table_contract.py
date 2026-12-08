"""The RIS tables as agreed.

Frozen once from the source, so a row that changes there fails here. That is the
point: a table edit is a contract edit and must show up in the diff.
"""

from __future__ import annotations

from pyrefman_ris.tables import FIELD_TAGS, PAGE_TAGS, TYPE_TO_CSL


def test_the_type_table_is_the_agreed_mapping() -> None:
    assert dict(TYPE_TO_CSL) == {
        "JOUR": "article-journal",
        "BOOK": "book",
        "CHAP": "chapter",
        "CONF": "paper-conference",
        "CPAPER": "paper-conference",
        "THES": "thesis",
        "RPRT": "report",
        "GEN": "article",
    }


def test_the_field_table_is_the_agreed_mapping() -> None:
    assert {k: list(v) for k, v in FIELD_TAGS.items()} == {
        "author": ["AU", "A1"],
        "editor": ["A2", "ED"],
        "title": ["TI", "T1"],
        "container-title": ["JO", "JF", "JA", "T2"],
        "collection-title": ["T3"],
        "publisher": ["PB"],
        "publisher-place": ["CY", "AD"],
        "issued": ["Y1", "PY", "DA"],
        "volume": ["VL"],
        "issue": ["IS"],
        "DOI": ["DO"],
        "URL": ["UR"],
        "abstract": ["AB"],
        "keyword": ["KW"],
        "note": ["N1"],
    }


def test_the_page_tags_are_the_agreed_pair() -> None:
    assert list(PAGE_TAGS) == ["SP", "EP"]


def test_no_tag_serves_two_csl_fields() -> None:
    tags = [tag for tags in FIELD_TAGS.values() for tag in tags]
    assert len(tags) == len(set(tags))
