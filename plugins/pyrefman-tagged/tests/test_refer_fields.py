"""Refer field details: the ``%0`` type table, its fallback and the DOI marker."""

from __future__ import annotations

import pytest
from pyrefman_tagged.refer import entries_from_text


@pytest.mark.parametrize(
    ("refer_name", "csl_type"),
    [
        ("Journal Article", "article-journal"),
        ("Book", "book"),
        ("Book Section", "chapter"),
        ("Conference Paper", "paper-conference"),
        ("Conference Proceedings", "paper-conference"),
        ("Thesis", "thesis"),
        ("Web Page", "webpage"),
        ("Generic", "article"),
    ],
)
def test_a_refer_type_name_maps_to_its_csl_type(refer_name: str, csl_type: str) -> None:
    entries, warnings = entries_from_text(f"%0 {refer_name}\n%T A record\n")

    assert warnings == []
    assert entries[0].type == csl_type


def test_an_unknown_type_imports_as_article_and_is_reported() -> None:
    entries, warnings = entries_from_text("%0 Klingon\n%T A record\n")

    assert entries[0].type == "article"
    assert warnings == ["record 1: unknown REFER record type 'Klingon'; imported as article"]


def test_a_doi_marker_is_stripped_from_the_report_number_tag() -> None:
    entries, warnings = entries_from_text(
        "%0 Journal Article\n%T A record\n%R doi:10.1000/example\n"
    )

    assert warnings == []
    assert entries[0].fields["DOI"] == "10.1000/example"
