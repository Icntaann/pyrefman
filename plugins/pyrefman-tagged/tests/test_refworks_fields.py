"""The RefWorks dialect's own rows: fields, types, authors, keywords, dates and pages.

Every assertion here is generated from :data:`pyrefman_tagged.refworks.REFWORKS`, so a row
that names the wrong tag or the wrong CSL field fails instead of quietly importing nothing.
The record shapes follow the Zotero translator's ``fieldMap`` (line 141) and type maps
(line 54); no standalone RefWorks fixture ships in this workspace.
"""

from __future__ import annotations

import pytest
from pyrefman_tagged.refworks import REFWORKS, entries_from_text


def _spelling(key: str) -> str:
    """The export spelling of a lower-cased type key, such as ``Book, Whole``."""
    return " ".join(word.capitalize() for word in key.split(" "))


@pytest.mark.parametrize(("tag", "csl_field"), sorted(REFWORKS.fields.items()))
def test_every_refworks_field_row_imports_its_csl_field(tag: str, csl_field: str) -> None:
    if tag == REFWORKS.title_tag:
        body = f"RT Journal Article\n{tag} the value\n"
    else:
        body = f"RT Journal Article\nT1 A record\n{tag} the value\n"

    entries, warnings = entries_from_text(body)

    assert warnings == []
    assert entries[0].fields[csl_field] == "the value"


@pytest.mark.parametrize(("type_key", "csl_type"), sorted(REFWORKS.type_names.items()))
def test_every_refworks_type_row_maps_to_its_csl_type(type_key: str, csl_type: str) -> None:
    body = f"RT {_spelling(type_key)}\nT1 A record\n"

    entries, warnings = entries_from_text(body)

    assert warnings == []
    assert entries[0].type == csl_type


@pytest.mark.parametrize("tag", REFWORKS.author_tags)
def test_every_author_tag_row_contributes_a_primary_author(tag: str) -> None:
    body = f"RT Journal Article\nT1 A record\n{tag} Brown, J.\n"

    entries, warnings = entries_from_text(body)

    assert warnings == []
    assert entries[0].fields["author"] == [{"family": "Brown", "given": "J."}]


@pytest.mark.parametrize("tag", REFWORKS.keyword_tags)
def test_every_keyword_tag_row_fills_the_keyword_field(tag: str) -> None:
    body = f"RT Journal Article\nT1 A record\n{tag} optics; crystals\n"

    entries, warnings = entries_from_text(body)

    assert warnings == []
    assert entries[0].fields["keyword"] == "optics, crystals"


@pytest.mark.parametrize("tag", REFWORKS.date_tags)
def test_every_date_tag_row_supplies_the_year(tag: str) -> None:
    body = f"RT Journal Article\nT1 A record\n{tag} 2020\n"

    entries, warnings = entries_from_text(body)

    assert warnings == []
    assert entries[0].fields["issued"] == {"date-parts": [[2020]]}


@pytest.mark.parametrize("tag", REFWORKS.start_page_tags)
def test_every_start_page_tag_row_supplies_the_page(tag: str) -> None:
    body = f"RT Journal Article\nT1 A record\n{tag} 101\n"

    entries, warnings = entries_from_text(body)

    assert warnings == []
    assert entries[0].fields["page"] == "101"


@pytest.mark.parametrize("tag", REFWORKS.end_page_tags)
def test_every_end_page_tag_row_supplies_the_page(tag: str) -> None:
    body = f"RT Journal Article\nT1 A record\n{tag} 202\n"

    entries, warnings = entries_from_text(body)

    assert warnings == []
    assert entries[0].fields["page"] == "202"


@pytest.mark.parametrize("tag", REFWORKS.doi_tags)
def test_every_doi_tag_row_fills_the_doi(tag: str) -> None:
    body = f"RT Journal Article\nT1 A record\n{tag} doi:10.1000/example\n"

    entries, warnings = entries_from_text(body)

    assert warnings == []
    assert entries[0].fields["DOI"] == "10.1000/example"


@pytest.mark.parametrize(("tag", "scheme"), sorted(REFWORKS.identifiers.items()))
def test_every_identifier_row_keeps_its_scheme(tag: str, scheme: str) -> None:
    body = f"RT Journal Article\nT1 A record\n{tag} 42\n"

    entries, warnings = entries_from_text(body)

    assert warnings == []
    assert entries[0].custom["identifiers"] == {scheme: "42"}


def test_an_unknown_reference_type_falls_back_to_article_and_is_reported() -> None:
    body = "RT Mystery Format\nT1 A record\n"

    entries, warnings = entries_from_text(body)

    assert entries[0].type == "article"
    assert warnings == [
        "record 1: unknown REFWORKS record type 'Mystery Format'; imported as article"
    ]
