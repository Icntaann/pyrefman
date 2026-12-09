"""Zotero dates and rows read through the reader, case by case.

Every expected value is one of the strings Zotero's own ``dateTest.js`` pins, a row of the
mapping tables, or a shape that must stay unread: the reader may not guess between two
locales' readings of the same digits. The tables themselves are frozen in
``test_zotero_mapping_table_contract.py``; the cases here walk each row through the reader.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
import zotero_support as support
from pyrefman_zotero import ZoteroSource
from pyrefman_zotero.mapping import (
    ACCESS_DATE,
    CREATOR_TYPES,
    DATE_FIELDS,
    FIELDS,
    ITEM_TYPES,
    NON_RECORDS,
    UNMAPPED_FIELDS,
    date_parts,
)

#: Item ids the row walk gives its own items, well clear of the fixture's rows.
ROW_ITEM = 40
#: Item type ids for a name the fixture's schema does not carry.
CUSTOM_TYPE = 1000

#: What a read of the fixture reports when no mapping falls back: its trashed item, the
#: attachment under it, the untitled item and the closing count.
FIXTURE_WARNINGS = [
    "BBBB2222: in the trash; skipped",
    "CCCC3333: under an item in the trash; skipped",
    "FFFF6666: no title; skipped",
    "3 items skipped: 1 in the trash, 1 under an item in the trash, 1 without a title",
]


@pytest.fixture(scope="session")
def fixture_template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """One built data directory, copied for every test that reads it.

    Building the schema and its rows costs more than every assertion in this file, so the
    rows are laid down once and each test gets its private copy to add to.
    """
    return support.build_data_directory(tmp_path_factory.mktemp("template") / "data")


@pytest.fixture
def data_directory(tmp_path: Path, fixture_template: Path) -> Path:
    """A private copy of the fixture's data directory, for one row."""
    target = tmp_path / "data"
    shutil.copytree(fixture_template, target)
    return target


def record_titled(data_directory: Path, title: str):
    """The one record whose title is exactly ``title``."""
    records = ZoteroSource(data_directory).read().records
    matches = [record for record in records if record.fields.get("title") == title]
    assert len(matches) == 1, [record.fields.get("title") for record in records]
    return matches[0]


def add_titled_item(data_directory: Path, title: str, *, item_id: int = ROW_ITEM) -> None:
    """Add a journal-article item carrying one title, and nothing else."""
    support.add_item(
        data_directory,
        item_id=item_id,
        key=f"ROW{item_id:05d}",
        item_type=4,
        type_name="journalArticle",
        title=title,
    )


CASES = [
    ("2021/2026", [[2021], [2026]]),
    ("2020-05-14", [[2020, 5, 14]]),
    ("2015-04", [[2015, 4]]),
    ("2015", [[2015]]),
    ("2021-2026", [[2021], [2026]]),
    ("2010-13", [[2010]]),
    ("2010-00", [[2010]]),
    ("2010-05-40", [[2010, 5]]),
    ("June 0, 2010", [[2010, 6]]),
    ("2016-02-27 22:00:00", [[2016, 2, 27]]),
    ("-0429~", [[-429]]),
    ("June 26, 2010", [[2010, 6, 26]]),
    ("26 June 2010", [[2010, 6, 26]]),
    ("Sep 2010", [[2010, 9]]),
    ("Published in 1999", [[1999]]),
    ("1/1/68", []),
    ("June", []),
    ("", []),
    ("no date here", []),
]


@pytest.mark.parametrize("text,expected", CASES)
def test_a_zotero_date_reads_as_csl_date_parts(text: str, expected: list[list[int]]) -> None:
    assert date_parts(text) == expected


@pytest.mark.parametrize("zotero_field,csl_field", sorted(FIELDS.items()))
def test_every_zotero_field_reads_as_its_csl_field(
    data_directory: Path, zotero_field: str, csl_field: str
) -> None:
    expected = f"value of {zotero_field}"
    if csl_field == "title":
        # A case, a statute and an email store their title in a field of their own; the
        # value goes into that field, never into a base title the database also has.
        support.add_item(
            data_directory,
            item_id=ROW_ITEM,
            key="ROWTITLE",
            item_type=4,
            type_name="journalArticle",
        )
        support.add_fields(data_directory, ROW_ITEM, {zotero_field: expected})
    else:
        add_titled_item(data_directory, "A Work")
        support.add_fields(data_directory, ROW_ITEM, {zotero_field: expected})

    record = record_titled(data_directory, expected if csl_field == "title" else "A Work")

    assert record.fields[csl_field] == expected


@pytest.mark.parametrize("zotero_field", DATE_FIELDS)
def test_every_issued_field_reads_as_issued_date_parts(
    data_directory: Path, zotero_field: str
) -> None:
    add_titled_item(data_directory, "A Work")
    support.add_fields(data_directory, ROW_ITEM, {zotero_field: "2020-05-14"})

    assert record_titled(data_directory, "A Work").fields["issued"] == {
        "date-parts": [[2020, 5, 14]]
    }


def test_the_access_date_reads_as_accessed_date_parts(data_directory: Path) -> None:
    add_titled_item(data_directory, "A Work")
    support.add_fields(data_directory, ROW_ITEM, {ACCESS_DATE: "2021/2026"})

    assert record_titled(data_directory, "A Work").fields["accessed"] == {
        "date-parts": [[2021], [2026]]
    }


@pytest.mark.parametrize("item_type,csl_type", sorted(ITEM_TYPES.items()))
def test_every_item_type_reads_as_its_csl_type(
    data_directory: Path, item_type: str, csl_type: str
) -> None:
    support.add_item(
        data_directory,
        item_id=ROW_ITEM,
        key="ROWTYPE1",
        item_type=CUSTOM_TYPE,
        type_name=item_type,
        title="A Work",
    )

    reading = ZoteroSource(data_directory).read()
    records, warnings = reading.records, reading.warnings

    assert [
        (record.type, record.fields["title"])
        for record in records
        if record.fields["title"] == "A Work"
    ] == [(csl_type, "A Work")]
    assert list(warnings) == FIXTURE_WARNINGS


@pytest.mark.parametrize("item_type", sorted(NON_RECORDS))
def test_a_non_record_item_type_never_becomes_a_record(
    data_directory: Path, item_type: str
) -> None:
    support.add_item(
        data_directory,
        item_id=ROW_ITEM,
        key="ROWTYPE2",
        item_type=CUSTOM_TYPE,
        type_name=item_type,
        title="A Non-Record",
    )

    reading = ZoteroSource(data_directory).read()
    records, warnings = reading.records, reading.warnings

    assert [record.fields["title"] for record in records] == [
        "On the Origin of Species",
        "Marbury v. Madison",
        "A Conference Paper",
        "A Datasheet",
    ]
    assert list(warnings) == [
        "BBBB2222: in the trash; skipped",
        "CCCC3333: under an item in the trash; skipped",
        "FFFF6666: no title; skipped",
        "3 items skipped: 1 in the trash, 1 under an item in the trash, 1 without a title",
    ]


def test_an_unmapped_item_type_becomes_an_article_and_is_reported_once_per_library(
    data_directory: Path,
) -> None:
    for item_id, type_id, library_id in (
        (ROW_ITEM, CUSTOM_TYPE, 1),
        (ROW_ITEM + 1, CUSTOM_TYPE + 1, 1),
        (ROW_ITEM + 2, CUSTOM_TYPE + 2, 3),
    ):
        support.add_item(
            data_directory,
            item_id=item_id,
            key=f"PREP{item_id:04d}",
            item_type=type_id,
            type_name="preprint",
            title=f"A Preprint {item_id}",
            library_id=library_id,
        )

    reading = ZoteroSource(data_directory).read()
    records, warnings = reading.records, reading.warnings

    assert [record.type for record in records if record.type == "article"] == [
        "article",
        "article",
        "article",
    ]
    assert list(warnings) == [
        *FIXTURE_WARNINGS[:-1],
        "library 1: item type 'preprint' has no CSL type; imported as article",
        "library 3: item type 'preprint' has no CSL type; imported as article",
        FIXTURE_WARNINGS[-1],
    ]


@pytest.mark.parametrize("zotero_field", sorted(UNMAPPED_FIELDS))
def test_every_unmapped_field_is_named_once_per_library(
    data_directory: Path, zotero_field: str
) -> None:
    for item_id in (ROW_ITEM, ROW_ITEM + 1):
        add_titled_item(data_directory, f"A Work {item_id}", item_id=item_id)
        support.add_fields(data_directory, item_id, {zotero_field: f"value {item_id}"})

    reading = ZoteroSource(data_directory).read()
    records, warnings = reading.records, reading.warnings

    assert len(records) == 6
    assert list(warnings) == [
        *FIXTURE_WARNINGS[:-1],
        f"library 1: field {zotero_field!r} has no CSL field; not imported",
        FIXTURE_WARNINGS[-1],
    ]
    titles = [record.fields.get("title") for record in records]
    assert f"A Work {ROW_ITEM}" in titles and f"A Work {ROW_ITEM + 1}" in titles
    assert f"value {ROW_ITEM}" not in [
        value for record in records for value in record.fields.values()
    ]


@pytest.mark.parametrize("creator_type,variable", sorted(CREATOR_TYPES.items()))
def test_every_creator_type_fills_its_name_variable(
    data_directory: Path, creator_type: str, variable: str
) -> None:
    add_titled_item(data_directory, "A Work")
    support.add_creator(
        data_directory, ROW_ITEM, creator_type=creator_type, last_name="Smith", first_name="Jane"
    )

    assert record_titled(data_directory, "A Work").fields[variable] == [
        {"family": "Smith", "given": "Jane"}
    ]


def test_an_unmapped_creator_type_becomes_a_contributor_and_is_reported_once_per_library(
    data_directory: Path,
) -> None:
    for item_id in (ROW_ITEM, ROW_ITEM + 1):
        add_titled_item(data_directory, f"A Work {item_id}", item_id=item_id)
        support.add_creator(
            data_directory,
            item_id,
            creator_type="programmer",
            last_name="Smith",
            first_name="Jane",
        )

    reading = ZoteroSource(data_directory).read()
    records, warnings = reading.records, reading.warnings

    contributors = [record.fields.get("contributor") for record in records]
    assert contributors.count([{"family": "Smith", "given": "Jane"}]) == 2
    assert list(warnings) == [
        *FIXTURE_WARNINGS[:-1],
        "library 1: creator type 'programmer' has no CSL name variable; imported as contributor",
        FIXTURE_WARNINGS[-1],
    ]


def test_a_single_field_name_stays_whole(data_directory: Path) -> None:
    add_titled_item(data_directory, "A Work")
    support.add_creator(
        data_directory,
        ROW_ITEM,
        creator_type="translator",
        last_name="Zotero Foundation",
        field_mode=1,
    )

    assert record_titled(data_directory, "A Work").fields["translator"] == [
        {"literal": "Zotero Foundation"}
    ]


def test_a_split_name_keeps_the_family_and_given_parts(data_directory: Path) -> None:
    add_titled_item(data_directory, "A Work")
    support.add_creator(data_directory, ROW_ITEM, creator_type="author", last_name="Smith")
    support.add_creator(
        data_directory,
        ROW_ITEM,
        creator_type="author",
        last_name="Jones",
        first_name="Ann",
        order_index=1,
    )

    assert record_titled(data_directory, "A Work").fields["author"] == [
        {"family": "Smith"},
        {"family": "Jones", "given": "Ann"},
    ]


def test_a_creator_with_no_name_at_all_is_skipped(data_directory: Path) -> None:
    add_titled_item(data_directory, "A Work")
    support.add_creator(data_directory, ROW_ITEM, creator_type="author", last_name="  ")

    assert "author" not in record_titled(data_directory, "A Work").fields


def test_tags_become_a_sorted_keyword(data_directory: Path) -> None:
    add_titled_item(data_directory, "A Work")
    support.add_tags(data_directory, ROW_ITEM, "Zotero", "metadata")

    assert record_titled(data_directory, "A Work").fields["keyword"] == "metadata, Zotero"


def test_a_collection_never_reaches_the_fields(data_directory: Path) -> None:
    add_titled_item(data_directory, "A Work")
    parent = support.add_collection(data_directory, ROW_ITEM, "Konferenzen")
    support.add_collection(data_directory, ROW_ITEM, "2024", parent_collection_id=parent)

    record = record_titled(data_directory, "A Work")

    assert record.fields == {"title": "A Work"}
    assert record.collections == ("Konferenzen", "Konferenzen/2024")


def test_a_field_holding_only_whitespace_is_omitted(data_directory: Path) -> None:
    add_titled_item(data_directory, "A Work")
    support.add_fields(data_directory, ROW_ITEM, {"volume": "   "})

    assert record_titled(data_directory, "A Work").fields == {"title": "A Work"}
