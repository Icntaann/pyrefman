"""The Ovid dialect's tag table, one row at a time.

The table is the contract: a row that names a CSL field either lands there or the test
fails. The same shape the other dialects use, so a wrong tag is caught here rather than in
a whole-export fixture.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pyrefman_tagged import OvidImporter
from pyrefman_tagged.ovid import OVID
from tagged_support import manager_with, write

from pyrefman import ReferenceManager


def import_one(tmp_path: Path, body: str) -> ReferenceManager:
    """A library that imported one Ovid document made of the given field lines."""
    manager = manager_with(tmp_path / "library", OvidImporter())
    manager.import_from(write(tmp_path / "one.txt", body))
    return manager


def field_body(tag: str, value: str) -> str:
    """A document carrying ``value`` under ``tag``, with a title unless that is the tag."""
    lines = ["<1>"]
    if tag != OVID.title_tag:
        lines += [OVID.title_tag, "  Base title"]
    lines += [tag, f"  {value}"]
    return "\n".join(lines) + "\n"


@pytest.mark.parametrize(("tag", "name"), sorted(OVID.fields.items()))
def test_every_field_row_reaches_its_csl_field(tmp_path: Path, tag: str, name: str) -> None:
    manager = import_one(tmp_path, field_body(tag, "Value"))

    reference = manager.find("")[0]
    assert reference.fields[name] == "Value"


@pytest.mark.parametrize("tag", OVID.author_tags)
def test_author_rows_split_one_name_per_semicolon(tmp_path: Path, tag: str) -> None:
    manager = import_one(tmp_path, field_body(tag, "Doe, Jane; Roe, Richard"))

    assert manager.find("")[0].fields["author"] == [
        {"family": "Doe", "given": "Jane"},
        {"family": "Roe", "given": "Richard"},
    ]


@pytest.mark.parametrize("tag", OVID.keyword_tags)
def test_keyword_rows_become_one_comma_list(tmp_path: Path, tag: str) -> None:
    manager = import_one(tmp_path, field_body(tag, "one;  two; three"))

    assert manager.find("")[0].fields["keyword"] == "one, two, three"


@pytest.mark.parametrize("tag", OVID.doi_tags)
def test_doi_rows_fill_doi(tmp_path: Path, tag: str) -> None:
    manager = import_one(tmp_path, field_body(tag, "10.1000/xyz123"))

    assert manager.find("")[0].fields["DOI"] == "10.1000/xyz123"


@pytest.mark.parametrize("tag", OVID.date_tags)
def test_date_rows_fill_issued(tmp_path: Path, tag: str) -> None:
    manager = import_one(tmp_path, field_body(tag, "2015"))

    assert manager.find("")[0].fields["issued"] == {"date-parts": [[2015]]}


@pytest.mark.parametrize(("tag", "scheme"), sorted(OVID.identifiers.items()))
def test_identifier_rows_fill_custom_identifiers(tmp_path: Path, tag: str, scheme: str) -> None:
    manager = import_one(tmp_path, field_body(tag, "00006236-201504000-00002."))

    assert (scheme, "00006236-201504000-00002") in manager.find("")[0].identifiers()


@pytest.mark.parametrize(("value", "csl_type"), sorted(OVID.type_names.items()))
def test_publication_type_values_map_to_csl(tmp_path: Path, value: str, csl_type: str) -> None:
    manager = import_one(tmp_path, field_body("Publication Type", value.title()))

    assert manager.find("")[0].type == csl_type


@pytest.mark.parametrize(
    ("source", "volume", "issue", "page", "year"),
    [
        ("Nursing Science Quarterly.   28(2):103-106, April 2015.", "28", "2", "103-106", 2015),
        ("Source Very Long Title.   28:103-106, April 2015.", "28", "", "103-106", 2015),
        ("Very Long Title. Vol 28(2) April 2015, 103-106.", "28", "2", "103-106", 2015),
    ],
)
def test_source_shapes_fill_the_citation_fields(
    tmp_path: Path, source: str, volume: str, issue: str, page: str, year: int
) -> None:
    manager = import_one(tmp_path, field_body("Source", source))

    fields = manager.find("")[0].fields
    assert fields["volume"] == volume
    assert fields.get("issue", "") == issue
    assert fields["page"] == page
    assert fields["issued"] == {"date-parts": [[year]]}
