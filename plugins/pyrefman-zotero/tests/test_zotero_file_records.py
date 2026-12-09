"""A stand-alone Zotero attachment or note becomes a File record of its own.

Zotero lets an attachment or a note hang on no parent item — a PDF dragged straight into
the library, a note written without one. ADR-0018 turns each into a Reference of CSL type
``document``, titled with its file name, carrying the file as a managed attachment. Every
literal below is the fixture row a test asserts against, not a value the reader computes.
"""

from __future__ import annotations

from pathlib import Path

import zotero_support as support
from pyrefman_zotero import ZoteroSource

from pyrefman import ReferenceManager
from pyrefman.adapters import DefaultLayout
from pyrefman.plugins import default_registry


def reference_titled(manager: ReferenceManager, title: str):
    """The one reference in this library carrying this title."""
    (reference,) = [record for record in manager.find("") if record.title == title]
    return reference


def attachment_named(reference, name: str):
    """The one attachment whose stored path ends in this file name."""
    (attachment,) = [item for item in reference.attachments if Path(item.path).name == name]
    return attachment


def test_a_standalone_attachment_becomes_a_document_titled_with_its_file_name(
    tmp_path: Path,
) -> None:
    data_directory = support.build_standalone_data_directory(tmp_path / "data")
    library = tmp_path / "library"
    manager = support.manager_at(library, ZoteroSource(data_directory))

    report = manager.import_source("zotero")

    reference = reference_titled(manager, "paper.pdf")
    assert reference.type == "document"
    assert reference.citation_key == "anon"
    paper = attachment_named(reference, "paper.pdf")
    assert paper.managed is True
    assert (library / paper.path).read_bytes() == support.STORED_BYTES
    assert reference.id in report.file_records


def test_a_standalone_note_becomes_a_document_carrying_its_markdown_file(
    tmp_path: Path,
) -> None:
    data_directory = support.build_standalone_data_directory(tmp_path / "data")
    library = tmp_path / "library"
    manager = support.manager_at(library, ZoteroSource(data_directory))

    manager.import_source("zotero")

    reference = reference_titled(manager, "KKKK1111-note.md")
    assert reference.type == "document"
    note = attachment_named(reference, "KKKK1111-note.md")
    assert note.managed is True
    assert note.source == "zotero"
    assert (library / note.path).read_bytes() == b"Loose thought."


def test_two_distinct_standalone_files_take_anon_then_anona(tmp_path: Path) -> None:
    data_directory = support.build_standalone_data_directory(tmp_path / "data")
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))

    manager.import_source("zotero")

    assert reference_titled(manager, "paper.pdf").citation_key == "anon"
    assert reference_titled(manager, "notes.pdf").citation_key == "anona"


def test_a_file_record_is_found_by_its_title(tmp_path: Path) -> None:
    data_directory = support.build_standalone_data_directory(tmp_path / "data")
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))
    manager.import_source("zotero")

    found = manager.find("paper.pdf")

    assert [reference.citation_key for reference in found] == ["anon"]
    assert [reference.type for reference in found] == ["document"]


def test_a_file_record_can_be_renamed_and_keeps_its_old_key_as_an_alias(
    tmp_path: Path,
) -> None:
    data_directory = support.build_standalone_data_directory(tmp_path / "data")
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))
    manager.import_source("zotero")

    renamed = manager.rename("anon", "loose-paper")

    assert renamed.citation_key == "loose-paper"
    assert renamed.all_keys() == ["loose-paper", "anon"]
    assert [reference.title for reference in manager.find("loose-paper")] == ["paper.pdf"]


def test_a_file_record_moves_with_its_file_when_organised(tmp_path: Path) -> None:
    data_directory = support.build_standalone_data_directory(tmp_path / "data")
    library = tmp_path / "library"
    manager = support.manager_at(library, ZoteroSource(data_directory))
    manager.import_source("zotero")
    before = Path(reference_titled(manager, "paper.pdf").attachments[0].path)

    reorganised = ReferenceManager(library, layout=DefaultLayout(library, pattern="{key}"))
    reorganised.organize()

    moved = reference_titled(reorganised, "paper.pdf")
    paper = attachment_named(moved, "paper.pdf")
    assert Path(paper.path).parent.name == moved.citation_key == "anon"
    assert (library / paper.path).read_bytes() == support.STORED_BYTES
    assert not (library / before).exists()


def test_a_file_record_survives_export_and_re_import_as_csl_yaml(tmp_path: Path) -> None:
    """The library's own CSL YAML round trip, not BibLaTeX: ``document`` is a CSL type."""
    data_directory = support.build_standalone_data_directory(tmp_path / "data")
    registry = default_registry()
    registry.register("sources", ZoteroSource(data_directory))
    manager = ReferenceManager(tmp_path / "library", registry=registry)
    manager.import_source("zotero")

    written = manager.export_to(tmp_path / "out.yaml", fmt="csl-yaml")
    second = ReferenceManager(tmp_path / "second")
    report = second.import_from(written, fmt="csl-yaml")

    reference = reference_titled(second, "paper.pdf")
    assert reference.type == "document"
    assert reference.citation_key == "anon"
    assert reference.id in report.added
    assert len(report.added) == 4, "every record of the library came back"


def test_a_trashed_standalone_item_gives_no_record_and_one_skip_line(
    tmp_path: Path,
) -> None:
    data_directory = support.build_standalone_data_directory(tmp_path / "data")
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))

    report = manager.import_source("zotero")

    assert manager.find("trashed.pdf") == []
    assert [line for line in report.warnings if "LLLL1212" in line] == [
        "LLLL1212: in the trash; skipped"
    ]
    assert report.warnings[-1] == "1 item skipped: 1 in the trash"
    assert not [path for path in report.files if path.endswith("trashed.pdf")]


def test_the_report_counts_file_records_apart_from_the_items_imported(
    tmp_path: Path,
) -> None:
    data_directory = support.build_standalone_data_directory(tmp_path / "data")
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))

    report = manager.import_source("zotero")

    datasheet = reference_titled(manager, "A Datasheet")
    assert datasheet.type == "document", "an ordinary Zotero document item"
    assert len(report.added) == 4, "the URL-only attachment became no record"
    assert len(report.file_records) == 3
    assert set(report.file_records) <= set(report.added)
    assert datasheet.id not in report.file_records


def test_a_url_only_standalone_attachment_creates_no_record_and_is_named_in_the_report(
    tmp_path: Path,
) -> None:
    """ADR-0018: a File record carries its file, and #85 gives a URL-only one no file."""
    data_directory = support.build_standalone_data_directory(tmp_path / "data")
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))

    report = manager.import_source("zotero")

    titles = [record.title for record in manager.find("")]
    assert "A Web Page" not in titles
    assert "https://example.org/page" not in titles
    assert "attachment URLONLY1: URL only (https://example.org/page)" in report.warnings


def test_two_standalone_files_sharing_a_title_merge_by_title(tmp_path: Path) -> None:
    """The second file's title matches the first, so it folds in as a second attachment."""
    data_directory = support.build_standalone_data_directory(tmp_path / "data")
    support.add_attachment(data_directory, 11, link_mode=0, path="storage:paper.pdf")
    support.storage_attachment(data_directory, "MMMM1111", "paper.pdf").write_bytes(
        support.SECOND_BYTES
    )
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))

    report = manager.import_source("zotero")

    reference = reference_titled(manager, "paper.pdf")
    assert reference.citation_key == "anon"
    assert sorted(Path(attachment.path).name for attachment in reference.attachments) == [
        "paper-f85b7a08.pdf",
        "paper.pdf",
    ]
    assert sorted(attachment.sha256 for attachment in reference.attachments) == sorted(
        [support.STORED_SHA256, support.SECOND_SHA256]
    )
    assert report.file_records[0] == reference.id, "the folded file created no second record"
    assert len(report.file_records) == 2, "the note's record is the only other File record"
    assert report.merged == [reference.id]


def test_a_standalone_note_with_no_text_is_reported_not_written(tmp_path: Path) -> None:
    data_directory = support.build_standalone_data_directory(tmp_path / "data")
    support.add_standalone_note(
        data_directory, 15, key="EMPTY001", note='<div class="zotero-note znv1"></div>'
    )
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))

    report = manager.import_source("zotero")

    assert [record for record in manager.find("") if record.title.startswith("EMPTY001")] == []
    assert "note EMPTY001: no text; skipped" in report.warnings
    assert len(report.file_records) == 3


def test_a_linked_standalone_file_stays_where_it_lies_and_is_titled_by_its_name(
    tmp_path: Path,
) -> None:
    data_directory = support.build_standalone_data_directory(tmp_path / "data")
    linked = tmp_path / "elsewhere.pdf"
    linked.write_bytes(support.LINKED_BYTES)
    support.add_standalone_attachment(
        data_directory, 15, key="LINK0001", link_mode=2, path=str(linked.resolve())
    )
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))

    manager.import_source("zotero")

    reference = reference_titled(manager, "elsewhere.pdf")
    (attachment,) = reference.attachments
    assert attachment.managed is False
    assert Path(attachment.path) == linked.resolve()
    assert attachment.sha256 == support.LINKED_SHA256


def test_a_standalone_stored_file_missing_from_disk_leaves_no_record(
    tmp_path: Path,
) -> None:
    """The record is the file, so a stored path with no file behind it records nothing."""
    data_directory = support.build_standalone_data_directory(tmp_path / "data")
    support.add_standalone_attachment(
        data_directory, 15, key="GONE0001", link_mode=0, path="storage:gone.pdf"
    )
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))

    report = manager.import_source("zotero")

    assert [line for line in report.warnings if "GONE0001" in line] == [
        "attachment GONE0001: file missing (gone.pdf)"
    ]
    assert sorted(record.title for record in manager.find("")) == [
        "A Datasheet",
        "KKKK1111-note.md",
        "notes.pdf",
        "paper.pdf",
    ]
    assert len(report.added) == 4


def test_a_standalone_linked_file_missing_from_disk_leaves_no_record(tmp_path: Path) -> None:
    """A linked path that names no readable file is reported, not recorded file-less."""
    data_directory = support.build_standalone_data_directory(tmp_path / "data")
    gone = tmp_path / "gone.pdf"
    support.add_standalone_attachment(
        data_directory, 15, key="LINK0001", link_mode=2, path=str(gone.resolve())
    )
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))

    report = manager.import_source("zotero")

    assert [line for line in report.warnings if "LINK0001" in line] == [
        f"attachment LINK0001: linked file not found ({gone.resolve()})"
    ]
    assert "gone.pdf" not in [record.title for record in manager.find("")]
    assert len(report.added) == 4


def test_an_embedded_image_under_a_standalone_note_is_reported_once(tmp_path: Path) -> None:
    data_directory = support.build_standalone_data_directory(tmp_path / "data")
    support.add_item(
        data_directory,
        item_id=15,
        key="IMG00001",
        item_type=14,
        type_name="attachment",
        parent_item_id=13,
    )
    support.add_attachment(data_directory, 15, link_mode=4, path="storage:image.png")
    support.storage_attachment(data_directory, "IMG00001", "image.png").write_bytes(
        support.IMAGE_BYTES
    )
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))

    report = manager.import_source("zotero")

    note = reference_titled(manager, "KKKK1111-note.md")
    assert [Path(attachment.path).name for attachment in note.attachments] == ["KKKK1111-note.md"]
    assert [line for line in report.warnings if "IMG00001" in line] == [
        "attachment IMG00001: embedded image skipped"
    ]


def test_an_embedded_image_under_a_trashed_standalone_note_follows_it(
    tmp_path: Path,
) -> None:
    data_directory = support.build_standalone_data_directory(tmp_path / "data")
    support.add_item(
        data_directory,
        item_id=15,
        key="IMG00001",
        item_type=14,
        type_name="attachment",
        parent_item_id=13,
    )
    support.add_attachment(data_directory, 15, link_mode=4, path="storage:image.png")
    support.trash(data_directory, 13)
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))

    report = manager.import_source("zotero")

    assert [record for record in manager.find("") if record.title.startswith("KKKK1111")] == []
    assert "KKKK1111: in the trash; skipped" in report.warnings
    assert [line for line in report.warnings if "IMG00001" in line] == [
        "IMG00001: under an item in the trash; skipped"
    ]


def test_a_standalone_embedded_image_is_reported_and_every_other_item_imports(
    tmp_path: Path,
) -> None:
    data_directory = support.build_standalone_data_directory(tmp_path / "data")
    support.add_standalone_attachment(
        data_directory, 15, key="IMG00001", link_mode=4, path="storage:image.png"
    )
    support.storage_attachment(data_directory, "IMG00001", "image.png").write_bytes(
        support.IMAGE_BYTES
    )
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))

    report = manager.import_source("zotero")

    assert [line for line in report.warnings if "IMG00001" in line] == [
        "attachment IMG00001: embedded image skipped"
    ]
    assert sorted(record.title for record in manager.find("")) == [
        "A Datasheet",
        "KKKK1111-note.md",
        "notes.pdf",
        "paper.pdf",
    ]
    assert len(report.file_records) == 3


def test_a_stored_attachments_item_data_title_is_not_its_file_name(tmp_path: Path) -> None:
    data_directory = support.build_standalone_data_directory(tmp_path / "data")
    support.add_fields(data_directory, 10, {"title": "Full Text PDF"})
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))

    manager.import_source("zotero")

    reference = reference_titled(manager, "paper.pdf")
    assert reference.type == "document"
    assert [record.title for record in manager.find("Full Text")] == []


def test_a_file_record_key_collides_with_a_known_key_and_takes_the_next_free_one(
    tmp_path: Path,
) -> None:
    data_directory = support.build_standalone_data_directory(tmp_path / "data")
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))
    manager.add({"title": "An Unrelated Work"}, key="anon")

    manager.import_source("zotero")

    assert reference_titled(manager, "An Unrelated Work").citation_key == "anon"
    assert reference_titled(manager, "paper.pdf").citation_key == "anona"
