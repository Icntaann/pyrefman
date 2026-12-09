"""A Zotero data directory read as a Source: synthetic database, real library.

The database is built by :mod:`zotero_support`, never Zotero's own, and every expected
value below is a literal from the fixture or from Zotero's schema. The tests read the
Source directly for what it decides — which libraries, which items, what a record carries,
what is reported — and go through ``ReferenceManager.import_source`` for what the library
decides, such as a second run adding nothing.
"""

from __future__ import annotations

import hashlib
import socket
from pathlib import Path

import pytest
import zotero_support as support
from pyrefman_zotero import ZoteroSource

from pyrefman import ReferenceManager
from pyrefman.adapters import DefaultLayout
from pyrefman.ports import Source

#: The four records the fixture holds, in the order the read returns them: the personal
#: library's items first, then the group's, then the publications library's.
EXPECTED_TITLES = [
    "On the Origin of Species",
    "Marbury v. Madison",
    "A Conference Paper",
    "A Datasheet",
]


def database_bytes(data_directory: Path) -> str:
    """The SHA-256 of the database file, as ``sha256sum`` would print it."""
    return hashlib.sha256(support.database(data_directory).read_bytes()).hexdigest()


def listing(data_directory: Path) -> list[str]:
    """Every name in the data directory."""
    return sorted(path.name for path in Path(data_directory).iterdir())


def test_a_personal_group_and_publications_library_are_read_and_a_feed_is_not(
    tmp_path: Path,
) -> None:
    data_directory = support.build_data_directory(tmp_path / "data")

    records, _ = ZoteroSource(data_directory).read()

    assert [record.fields["title"] for record in records] == EXPECTED_TITLES
    assert "A Nature Article" not in [record.fields["title"] for record in records]


def test_a_record_carries_the_csl_type_and_the_title_of_its_item(tmp_path: Path) -> None:
    data_directory = support.build_data_directory(tmp_path / "data")

    records, _ = ZoteroSource(data_directory).read()

    assert [(record.type, record.fields["title"]) for record in records] == [
        ("article-journal", "On the Origin of Species"),
        ("legal_case", "Marbury v. Madison"),
        ("paper-conference", "A Conference Paper"),
        ("document", "A Datasheet"),
    ]


def test_a_title_stored_in_the_types_own_field_is_read_and_trimmed(tmp_path: Path) -> None:
    data_directory = support.build_data_directory(tmp_path / "data")
    support.add_item(
        data_directory,
        item_id=20,
        key="HHHH2020",
        item_type=17,
        type_name="case",
        title="  Roe v. Wade  ",
    )

    records, _ = ZoteroSource(data_directory).read()

    assert ("legal_case", "Roe v. Wade") in [
        (record.type, record.fields["title"]) for record in records
    ]


def test_a_read_leaves_the_database_byte_identical_and_creates_no_file_of_its_own(
    tmp_path: Path,
) -> None:
    data_directory = support.build_data_directory(tmp_path / "data")
    before = database_bytes(data_directory)
    listing_before = listing(data_directory)
    # No write permission on the file, so the read can only succeed by opening it read-only.
    support.database(data_directory).chmod(0o444)

    records, _ = ZoteroSource(data_directory).read()

    assert [record.fields["title"] for record in records] == EXPECTED_TITLES
    assert database_bytes(data_directory) == before
    # A read-only connection may create SQLite's own WAL companions and nothing else.
    assert set(listing(data_directory)) - set(listing_before) <= {
        "zotero.sqlite-shm",
        "zotero.sqlite-wal",
    }
    assert set(listing(data_directory)) <= {
        "zotero.sqlite",
        "zotero.sqlite-shm",
        "zotero.sqlite-wal",
        "storage",
    }


def test_a_trashed_item_and_an_item_under_a_trashed_one_are_reported_separately(
    tmp_path: Path,
) -> None:
    data_directory = support.build_data_directory(tmp_path / "data")

    _, warnings = ZoteroSource(data_directory).read()

    assert warnings == [
        "BBBB2222: in the trash; skipped",
        "CCCC3333: under an item in the trash; skipped",
        "FFFF6666: no title; skipped",
        "3 items skipped: 1 in the trash, 1 under an item in the trash, 1 without a title",
    ]


def test_a_library_with_nothing_skipped_reports_no_count(tmp_path: Path) -> None:
    data_directory = support.create_database(tmp_path / "data")

    records, warnings = ZoteroSource(data_directory).read()

    assert (records, warnings) == ([], [])


def test_an_item_without_a_title_is_reported_and_never_created(tmp_path: Path) -> None:
    data_directory = support.build_data_directory(tmp_path / "data")
    support.add_item(
        data_directory,
        item_id=21,
        key="JJJJ2121",
        item_type=4,
        type_name="journalArticle",
        title="   ",
    )

    records, warnings = ZoteroSource(data_directory).read()

    assert [record.fields["title"] for record in records] == EXPECTED_TITLES
    assert "JJJJ2121: no title; skipped" in warnings
    assert (
        "4 items skipped: 1 in the trash, 1 under an item in the trash, 2 without a title"
        in warnings
    )


def test_an_item_type_without_a_csl_type_becomes_an_article_and_is_reported(
    tmp_path: Path,
) -> None:
    data_directory = support.build_data_directory(tmp_path / "data")
    support.add_item(
        data_directory,
        item_id=22,
        key="KKKK2222",
        item_type=1000,
        type_name="preprint",
        title="A Preprint",
    )

    records, warnings = ZoteroSource(data_directory).read()

    assert [(record.type, record.fields["title"]) for record in records] == [
        ("article-journal", "On the Origin of Species"),
        ("legal_case", "Marbury v. Madison"),
        ("article", "A Preprint"),
        ("paper-conference", "A Conference Paper"),
        ("document", "A Datasheet"),
    ]
    assert warnings == [
        "BBBB2222: in the trash; skipped",
        "CCCC3333: under an item in the trash; skipped",
        "FFFF6666: no title; skipped",
        "library 1: item type 'preprint' has no CSL type; imported as article",
        "3 items skipped: 1 in the trash, 1 under an item in the trash, 1 without a title",
    ]


def test_a_note_or_attachment_under_a_living_item_is_not_a_record_and_not_reported(
    tmp_path: Path,
) -> None:
    data_directory = support.build_data_directory(tmp_path / "data")
    support.add_item(
        data_directory,
        item_id=23,
        key="MMMM2323",
        item_type=14,
        type_name="attachment",
        parent_item_id=1,
    )
    support.add_attachment(data_directory, 23, link_mode=0, path="storage:paper.pdf")
    support.storage_attachment(data_directory, "MMMM2323", "paper.pdf").write_bytes(
        b"%PDF attached"
    )

    records, warnings = ZoteroSource(data_directory).read()

    assert [record.fields["title"] for record in records] == EXPECTED_TITLES
    assert warnings == [
        "BBBB2222: in the trash; skipped",
        "CCCC3333: under an item in the trash; skipped",
        "FFFF6666: no title; skipped",
        "3 items skipped: 1 in the trash, 1 under an item in the trash, 1 without a title",
    ]


def test_a_read_sees_a_row_a_wal_writer_committed(tmp_path: Path) -> None:
    data_directory = support.build_data_directory(tmp_path / "data")
    writer = support.writer_connection(data_directory)
    try:
        support.insert_item(writer, item_id=30, key="QQQQ3030", title="A Fresh Article")
        writer.commit()

        records, _ = ZoteroSource(data_directory).read()
    finally:
        writer.close()

    assert "A Fresh Article" in [record.fields["title"] for record in records]


def test_a_read_of_a_live_wal_database_returns_the_committed_state(tmp_path: Path) -> None:
    data_directory = support.build_data_directory(tmp_path / "data")
    writer = support.writer_connection(data_directory)
    try:
        writer.execute("BEGIN IMMEDIATE")
        support.insert_item(writer, item_id=31, key="RRRR3131", title="A Held Article")

        during, _ = ZoteroSource(data_directory).read()

        writer.commit()
        after, _ = ZoteroSource(data_directory).read()
    finally:
        writer.close()

    assert "A Held Article" not in [record.fields["title"] for record in during]
    assert "A Held Article" in [record.fields["title"] for record in after]


def test_a_missing_database_raises(tmp_path: Path) -> None:
    (tmp_path / "data").mkdir()

    with pytest.raises(FileNotFoundError, match="zotero.sqlite"):
        ZoteroSource(tmp_path / "data").read()


def test_a_file_that_is_not_a_database_raises(tmp_path: Path) -> None:
    data_directory = tmp_path / "data"
    data_directory.mkdir()
    support.database(data_directory).write_bytes(b"not a database")

    with pytest.raises(ValueError, match="could not be read as a Zotero database"):
        ZoteroSource(data_directory).read()


def test_the_source_satisfies_the_protocol() -> None:
    assert isinstance(ZoteroSource(), Source)
    assert ZoteroSource().name == "zotero"


def test_the_default_data_directory_is_resolved_when_the_library_is_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "home"
    support.build_data_directory(home / "Zotero")
    monkeypatch.setenv("HOME", str(home))
    source = ZoteroSource()

    records, _ = source.read()

    assert [record.fields["title"] for record in records] == EXPECTED_TITLES


def test_a_storage_directory_reads_the_data_directory_around_it(tmp_path: Path) -> None:
    data_directory = support.build_data_directory(tmp_path / "data")

    records, _ = ZoteroSource(data_directory / "storage").read()

    assert [record.fields["title"] for record in records] == EXPECTED_TITLES


def test_the_import_reaches_no_network(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("a Zotero import must not open a socket")

    data_directory = support.build_data_directory(tmp_path / "data")
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))
    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)

    report = manager.import_source("zotero")

    assert len(report.added) == 4


def test_a_second_run_adds_nothing_and_the_report_names_the_merges(tmp_path: Path) -> None:
    data_directory = support.build_data_directory(tmp_path / "data")
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))
    first = manager.import_source("zotero")

    second = manager.import_source("zotero")

    assert len(first.added) == 4
    assert second.added == []
    assert second.merged == first.added
    assert second.source_name == "zotero"
    assert [
        reference.title for reference in sorted(manager.find(""), key=lambda ref: ref.title)
    ] == sorted(EXPECTED_TITLES)


def test_a_record_carries_the_bibliographic_substance_of_its_item(tmp_path: Path) -> None:
    data_directory = support.build_data_directory(tmp_path / "data")
    support.add_item(
        data_directory, item_id=40, key="META0001", item_type=4, type_name="journalArticle"
    )
    support.add_fields(
        data_directory,
        40,
        {
            "title": "Zotero and CSL",
            "publicationTitle": "Journal of Examples",
            "volume": "12",
            "issue": "3",
            "pages": "263-274",
            "date": "2020-05-14",
            "DOI": "10.1000/xyz123",
        },
    )
    support.add_creator(
        data_directory, 40, creator_type="author", last_name="Smith", first_name="Jane"
    )
    support.add_creator(
        data_directory,
        40,
        creator_type="translator",
        last_name="Zotero Foundation",
        field_mode=1,
        order_index=1,
    )
    support.add_tags(data_directory, 40, "Zotero", "metadata")
    support.add_collection(data_directory, 40, "Konferenzen")

    records, _ = ZoteroSource(data_directory).read()

    record = next(record for record in records if record.fields.get("title") == "Zotero and CSL")
    assert record.type == "article-journal"
    assert record.fields == {
        "title": "Zotero and CSL",
        "container-title": "Journal of Examples",
        "volume": "12",
        "issue": "3",
        "page": "263-274",
        "issued": {"date-parts": [[2020, 5, 14]]},
        "DOI": "10.1000/xyz123",
        "author": [{"family": "Smith", "given": "Jane"}],
        "translator": [{"literal": "Zotero Foundation"}],
        "keyword": "metadata, Zotero",
    }
    assert record.collections == ()


def reference_titled(manager: ReferenceManager, title: str):
    """The one record a test imported under this title."""
    (reference,) = [record for record in manager.find("") if record.title == title]
    return reference


def attachment_named(reference, name: str):
    """The one attachment whose stored path ends in this file name."""
    (attachment,) = [item for item in reference.attachments if Path(item.path).name == name]
    return attachment


def test_a_stored_attachment_is_copied_managed_and_moves_with_its_record(
    tmp_path: Path,
) -> None:
    data_directory = support.build_attachment_data_directory(tmp_path / "data")
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))

    manager.import_source("zotero")

    reference = reference_titled(manager, "On the Origin of Species")
    paper = attachment_named(reference, "paper.pdf")
    assert paper.managed is True
    assert paper.sha256 == support.STORED_SHA256
    assert (tmp_path / "library" / paper.path).read_bytes() == support.STORED_BYTES
    before = Path(paper.path)

    library = tmp_path / "library"
    reorganised = ReferenceManager(library, layout=DefaultLayout(library, pattern="{key}"))
    reorganised.organize()

    moved = reference_titled(reorganised, "On the Origin of Species")
    paper_after = attachment_named(moved, "paper.pdf")
    assert Path(paper_after.path).parent.name == moved.citation_key
    assert (library / paper_after.path).read_bytes() == support.STORED_BYTES
    assert not (library / before).exists()
