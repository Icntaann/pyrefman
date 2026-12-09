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


def record_line(report, needle: str, expected: str) -> None:
    """Prove the report carries one line naming this key, prefixed and indexed.

    ``expected`` is the sentence the Source itself wrote. The import puts the citation key
    the record was accepted under in front of it and files the same line under that key in
    ``record_warnings``, so a caller can answer for one record without the flat list.
    """
    matches = [line for line in report.warnings if needle in line]
    assert len(matches) == 1, matches
    key, separator, rest = matches[0].partition(": ")
    assert separator and rest == expected, matches[0]
    assert matches[0] in report.record_warnings[key], "the line is indexed under its record"


def test_a_personal_group_and_publications_library_are_read_and_a_feed_is_not(
    tmp_path: Path,
) -> None:
    data_directory = support.build_data_directory(tmp_path / "data")

    records = ZoteroSource(data_directory).read().records

    assert [record.fields["title"] for record in records] == EXPECTED_TITLES
    assert "A Nature Article" not in [record.fields["title"] for record in records]


def test_a_record_carries_the_csl_type_and_the_title_of_its_item(tmp_path: Path) -> None:
    data_directory = support.build_data_directory(tmp_path / "data")

    records = ZoteroSource(data_directory).read().records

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

    records = ZoteroSource(data_directory).read().records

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

    records = ZoteroSource(data_directory).read().records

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

    warnings = ZoteroSource(data_directory).read().warnings

    assert list(warnings) == [
        "BBBB2222: in the trash; skipped",
        "CCCC3333: under an item in the trash; skipped",
        "FFFF6666: no title; skipped",
        "3 items skipped: 1 in the trash, 1 under an item in the trash, 1 without a title",
    ]


def test_a_library_with_nothing_skipped_reports_no_count(tmp_path: Path) -> None:
    data_directory = support.create_database(tmp_path / "data")

    reading = ZoteroSource(data_directory).read()
    records, warnings = reading.records, reading.warnings

    assert (records, warnings) == ((), ())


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

    reading = ZoteroSource(data_directory).read()
    records, warnings = reading.records, reading.warnings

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

    reading = ZoteroSource(data_directory).read()
    records, warnings = reading.records, reading.warnings

    assert [(record.type, record.fields["title"]) for record in records] == [
        ("article-journal", "On the Origin of Species"),
        ("legal_case", "Marbury v. Madison"),
        ("article", "A Preprint"),
        ("paper-conference", "A Conference Paper"),
        ("document", "A Datasheet"),
    ]
    assert list(warnings) == [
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

    reading = ZoteroSource(data_directory).read()
    records, warnings = reading.records, reading.warnings

    assert [record.fields["title"] for record in records] == EXPECTED_TITLES
    assert list(warnings) == [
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

        records = ZoteroSource(data_directory).read().records
    finally:
        writer.close()

    assert "A Fresh Article" in [record.fields["title"] for record in records]


def test_a_read_of_a_live_wal_database_returns_the_committed_state(tmp_path: Path) -> None:
    data_directory = support.build_data_directory(tmp_path / "data")
    writer = support.writer_connection(data_directory)
    try:
        writer.execute("BEGIN IMMEDIATE")
        support.insert_item(writer, item_id=31, key="RRRR3131", title="A Held Article")

        during = ZoteroSource(data_directory).read().records

        writer.commit()
        after = ZoteroSource(data_directory).read().records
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

    records = source.read().records

    assert [record.fields["title"] for record in records] == EXPECTED_TITLES


def test_a_storage_directory_reads_the_data_directory_around_it(tmp_path: Path) -> None:
    data_directory = support.build_data_directory(tmp_path / "data")

    records = ZoteroSource(data_directory / "storage").read().records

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

    records = ZoteroSource(data_directory).read().records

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
    assert record.collections == ("Konferenzen",)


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


def test_a_linked_attachment_keeps_its_absolute_path_and_is_never_moved(
    tmp_path: Path,
) -> None:
    data_directory = support.build_attachment_data_directory(tmp_path / "data")
    linked = Path(data_directory) / "papers" / "elsewhere.pdf"
    before = (linked.read_bytes(), linked.stat().st_mtime_ns)
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))

    manager.import_source("zotero")
    manager.organize()

    reference = reference_titled(manager, "On the Origin of Species")
    attachment = attachment_named(reference, "elsewhere.pdf")
    assert attachment.managed is False
    assert Path(attachment.path) == linked.resolve()
    assert attachment.sha256 == support.LINKED_SHA256
    assert (linked.read_bytes(), linked.stat().st_mtime_ns) == before


def test_a_linked_path_relative_to_the_base_pref_is_resolved_through_the_legacy_profile(
    tmp_path: Path,
) -> None:
    """The fixture keeps ``prefs.js`` in the profile next to ``data/``, the legacy layout."""
    data_directory = support.build_attachment_data_directory(tmp_path / "data")
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))

    manager.import_source("zotero")

    reference = reference_titled(manager, "On the Origin of Species")
    attachment = attachment_named(reference, "relative.pdf")
    expected = (Path(data_directory) / "base" / "papers" / "relative.pdf").resolve()
    assert Path(attachment.path) == expected
    assert attachment.managed is False
    assert attachment.sha256 == support.RELATIVE_SHA256


def test_an_explicit_prefs_file_resolves_a_modern_profile(tmp_path: Path) -> None:
    data_directory = support.build_attachment_data_directory(tmp_path / "data")
    profile = tmp_path / "profile"
    profile.mkdir()
    (Path(data_directory).parent / "prefs.js").rename(profile / "prefs.js")

    reading = ZoteroSource(data_directory, prefs_file=profile).read()
    records, warnings = reading.records, reading.warnings

    assert not any("RELA0001" in line for line in warnings)
    record = next(record for record in records if record.fields["title"] == EXPECTED_TITLES[0])
    relative = next(
        source_file
        for source_file in record.files
        if Path(source_file.path or "").name == "relative.pdf"
    )
    assert Path(relative.path) == (Path(data_directory) / "base" / "papers" / "relative.pdf")


def test_a_relative_linked_path_without_the_pref_is_reported_not_invented(
    tmp_path: Path,
) -> None:
    data_directory = support.build_attachment_data_directory(tmp_path / "data")
    (Path(data_directory).parent / "prefs.js").unlink()

    records = ZoteroSource(data_directory).read().records

    record = next(record for record in records if record.fields["title"] == EXPECTED_TITLES[0])
    assert (
        "attachment RELA0001: linked file not found (attachments:papers/relative.pdf)"
        in record.warnings
    )
    assert all(Path(source_file.path or "").name != "relative.pdf" for source_file in record.files)


def test_a_url_only_attachment_creates_no_file_and_is_named_in_the_report(
    tmp_path: Path,
) -> None:
    data_directory = support.build_attachment_data_directory(tmp_path / "data")
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))

    report = manager.import_source("zotero")

    record_line(report, "URL00001", "attachment URL00001: URL only (https://example.org/article)")
    reference = reference_titled(manager, "On the Origin of Species")
    assert all("example.org" not in attachment.path for attachment in reference.attachments)


def test_an_embedded_image_is_skipped_and_reported_once_per_attachment_key(
    tmp_path: Path,
) -> None:
    data_directory = support.build_attachment_data_directory(tmp_path / "data")

    reading = ZoteroSource(data_directory).read()
    records, warnings = reading.records, reading.warnings

    assert [line for line in warnings if "embedded image" in line] == [
        "attachment IMG00001: embedded image skipped",
        "attachment IMG00002: embedded image skipped",
    ]
    record = next(record for record in records if record.fields["title"] == EXPECTED_TITLES[0])
    assert all(Path(source_file.path or "").name != "image.png" for source_file in record.files)


def test_the_same_bytes_are_attached_once_to_a_record_and_stay_once_across_runs(
    tmp_path: Path,
) -> None:
    """Pins the sharing case ``attach`` deduplicates: two attachment rows of *one* record
    that hold the same bytes, and a second import of the same library. Two different
    records each owning a copy would be two records' files, not a duplicate."""
    data_directory = support.build_attachment_data_directory(tmp_path / "data")
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))

    manager.import_source("zotero")

    reference = reference_titled(manager, "On the Origin of Species")
    same_bytes = [
        attachment
        for attachment in reference.attachments
        if attachment.sha256 == support.STORED_SHA256
    ]
    assert len(same_bytes) == 1
    assert Path(same_bytes[0].path).name == "paper.pdf"
    assert sorted(Path(attachment.path).name for attachment in reference.attachments) == [
        "AAAA1111-note.md",
        "elsewhere.pdf",
        "index.html",
        "paper.pdf",
        "relative.pdf",
    ]
    assert {
        Path(attachment.path).name for attachment in reference.attachments if attachment.managed
    } == {"AAAA1111-note.md", "index.html", "paper.pdf"}
    before = sorted((attachment.path, attachment.sha256) for attachment in reference.attachments)

    second = manager.import_source("zotero")

    after = reference_titled(manager, "On the Origin of Species")
    assert second.added == []
    assert (
        sorted((attachment.path, attachment.sha256) for attachment in after.attachments) == before
    )


def test_a_stored_file_missing_from_disk_is_one_warning_and_every_item_still_imports(
    tmp_path: Path,
) -> None:
    data_directory = support.build_attachment_data_directory(tmp_path / "data")
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))

    report = manager.import_source("zotero")

    record_line(report, "GONE0001", "attachment GONE0001: file missing (gone.pdf)")
    assert sorted(reference.title for reference in manager.find("")) == sorted(EXPECTED_TITLES)
    reference = reference_titled(manager, "On the Origin of Species")
    assert all(Path(attachment.path).name != "gone.pdf" for attachment in reference.attachments)
    assert len(reference.attachments) == 5


def test_an_unknown_link_mode_is_one_warning_and_the_rest_of_the_item_still_imports(
    tmp_path: Path,
) -> None:
    data_directory = support.build_attachment_data_directory(tmp_path / "data")
    support.add_attachment(data_directory, 45, link_mode=9, path="storage:unknown.bin")

    report = support.manager_at(tmp_path / "library", ZoteroSource(data_directory)).import_source(
        "zotero"
    )

    record_line(report, "URL00001", "attachment URL00001: unknown link mode 9")
    assert not any("URL only" in line for line in report.warnings)
    assert len(report.added) == 4


def test_a_stored_url_snapshot_copies_only_the_named_file_and_says_so(tmp_path: Path) -> None:
    data_directory = support.build_attachment_data_directory(tmp_path / "data")

    records = ZoteroSource(data_directory).read().records

    record = next(record for record in records if record.fields["title"] == EXPECTED_TITLES[0])
    assert (
        "attachment SNAP0001: snapshot: only index.html copied; the snapshot's other "
        "assets were not copied" in record.warnings
    )
    names = {Path(source_file.path or "").name for source_file in record.files}
    assert "index.html" in names
    assert "snapshot.css" not in names


def test_a_snapshot_with_no_other_assets_is_not_reported(tmp_path: Path) -> None:
    data_directory = support.build_attachment_data_directory(tmp_path / "data")
    (Path(data_directory) / "storage" / "SNAP0001" / "snapshot.css").unlink()

    warnings = ZoteroSource(data_directory).read().warnings

    assert not any("SNAP0001" in line for line in warnings)


def test_an_attachment_key_outside_the_storage_pattern_is_refused(tmp_path: Path) -> None:
    data_directory = support.build_attachment_data_directory(tmp_path / "data")
    support.set_item_key(data_directory, 40, "badkey01")

    report = support.manager_at(tmp_path / "library", ZoteroSource(data_directory)).import_source(
        "zotero"
    )

    record_line(report, "badkey01", "attachment badkey01: invalid key")
    assert all("paper.pdf" not in path for path in report.files)
    assert len(report.added) == 4


def test_a_separator_in_a_stored_leaf_is_one_warning_and_never_escapes(
    tmp_path: Path,
) -> None:
    data_directory = support.build_attachment_data_directory(tmp_path / "data")
    support.add_attachment(data_directory, 40, link_mode=0, path="storage:../escaped.pdf")

    report = support.manager_at(tmp_path / "library", ZoteroSource(data_directory)).import_source(
        "zotero"
    )

    record_line(report, "STOR0001", "attachment STOR0001: invalid stored path (../escaped.pdf)")
    assert all("escaped.pdf" not in path for path in report.files)
    assert len(report.added) == 4


def test_an_empty_stored_path_is_one_warning_and_attaches_nothing(tmp_path: Path) -> None:
    data_directory = support.build_attachment_data_directory(tmp_path / "data")
    support.add_attachment(data_directory, 41, link_mode=0, path="")

    report = support.manager_at(tmp_path / "library", ZoteroSource(data_directory)).import_source(
        "zotero"
    )

    record_line(report, "STOR0002", "attachment STOR0002: no stored path")
    assert len(report.added) == 4


def test_a_zotero_leftover_leaf_is_skipped_without_a_report_line(tmp_path: Path) -> None:
    data_directory = support.build_attachment_data_directory(tmp_path / "data")
    support.add_attachment(data_directory, 41, link_mode=0, path="storage:.zotero-ft-cache")

    reading = ZoteroSource(data_directory).read()
    records, warnings = reading.records, reading.warnings

    assert not any("STOR0002" in line for line in warnings)
    record = next(record for record in records if record.fields["title"] == EXPECTED_TITLES[0])
    assert all(
        Path(source_file.path or "").name != ".zotero-ft-cache" for source_file in record.files
    )


def test_a_url_only_child_of_a_note_gets_its_normal_report_line(tmp_path: Path) -> None:
    data_directory = support.build_attachment_data_directory(tmp_path / "data")
    support.add_item(
        data_directory,
        item_id=52,
        key="NURL0001",
        item_type=14,
        type_name="attachment",
        parent_item_id=47,
    )
    support.add_attachment(data_directory, 52, link_mode=3, path=None)
    support.add_fields(data_directory, 52, {"url": "https://example.org/note-child"})

    warnings = ZoteroSource(data_directory).read().warnings

    assert "attachment NURL0001: URL only (https://example.org/note-child)" in warnings
    assert not any("NURL0001: embedded" in line for line in warnings)
    assert [line for line in warnings if "embedded image" in line] == [
        "attachment IMG00001: embedded image skipped",
        "attachment IMG00002: embedded image skipped",
    ]


def test_an_embedded_image_in_a_feed_library_is_not_reported(tmp_path: Path) -> None:
    data_directory = support.build_attachment_data_directory(tmp_path / "data")
    support.add_item(
        data_directory,
        item_id=50,
        key="FEED0001",
        item_type=1,
        type_name="note",
        library_id=5,
        parent_item_id=5,
    )
    support.add_item(
        data_directory,
        item_id=51,
        key="FIMG0001",
        item_type=14,
        type_name="attachment",
        library_id=5,
        parent_item_id=50,
    )
    support.add_attachment(data_directory, 51, link_mode=4, path="storage:image.png")
    support.storage_attachment(data_directory, "FIMG0001", "image.png").write_bytes(
        support.IMAGE_BYTES
    )

    warnings = ZoteroSource(data_directory).read().warnings

    assert not any("FIMG0001" in line for line in warnings)


def test_a_note_under_a_trashed_item_does_not_report_its_images(tmp_path: Path) -> None:
    data_directory = support.build_attachment_data_directory(tmp_path / "data")
    support.trash(data_directory, 1)

    warnings = ZoteroSource(data_directory).read().warnings

    assert not any("embedded image" in line for line in warnings)
