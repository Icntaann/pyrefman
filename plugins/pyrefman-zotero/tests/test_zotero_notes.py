"""A Zotero note becomes a Markdown attachment of the record it hangs on.

The note's HTML is converted with ``markdownify`` and handed to the import as a
:class:`~pyrefman.core.importing.SourceFile` whose bytes are already the Markdown, so the
file travels with its record like any stored attachment. Every expected string below is the
literal output of ``markdownify`` 1.2.4 for the fixture's HTML with its default options.
"""

from __future__ import annotations

import tomllib
from importlib.metadata import distribution
from pathlib import Path

import zotero_support as support
from pyrefman_zotero import ZoteroSource

from pyrefman import ReferenceManager
from pyrefman.adapters import DefaultLayout


def attachment_named(reference, name: str):
    """The one attachment whose stored path ends in this file name."""
    return next(
        attachment for attachment in reference.attachments if Path(attachment.path).name == name
    )


def record_titled(records, title: str):
    """The one record carrying this title."""
    return next(record for record in records if record.fields["title"] == title)


def reference_titled(manager, title: str):
    """The one reference in this library carrying this title."""
    return next(reference for reference in manager.find("") if reference.title == title)


def note_files(record) -> dict[str, bytes]:
    """The Markdown files of one Source record, by file name."""
    return {
        source_file.name: source_file.content or b""
        for source_file in record.files
        if source_file.name.endswith(".md")
    }


def test_a_note_with_two_paragraphs_becomes_a_markdown_file(tmp_path: Path) -> None:
    data_directory = support.build_note_data_directory(tmp_path / "data")

    records = ZoteroSource(data_directory).read().records

    record = record_titled(records, "On the Origin of Species")
    assert note_files(record)["AAAA1111-note.md"] == b"First line.\n\nSecond line."


def test_a_notes_emphasis_lists_and_link_keep_their_markdown_markup(tmp_path: Path) -> None:
    """Each shape Zotero writes converts to the Markdown a reader expects."""
    data_directory = support.build_note_data_directory(tmp_path / "data")

    records = ZoteroSource(data_directory).read().records

    files = note_files(record_titled(records, "On the Origin of Species"))
    assert files["AAAA1111-note-2.md"] == b"A *slanted* word and a **bold** one."
    assert files["AAAA1111-note-3.md"] == b"* Alpha\n* Beta"
    assert files["AAAA1111-note-4.md"] == b"1. First\n2. Second"
    assert files["AAAA1111-note-5.md"] == b"See [the paper](https://example.org/paper)."
    # The ``znv1`` wrapper Zotero still adds on save costs nothing.
    assert files["AAAA1111-note-6.md"] == b"Child"


def test_every_note_of_one_item_gets_its_own_numbered_file(tmp_path: Path) -> None:
    data_directory = support.build_note_data_directory(tmp_path / "data")

    records = ZoteroSource(data_directory).read().records

    names = list(note_files(record_titled(records, "On the Origin of Species")))
    assert names == [
        "AAAA1111-note.md",
        "AAAA1111-note-2.md",
        "AAAA1111-note-3.md",
        "AAAA1111-note-4.md",
        "AAAA1111-note-5.md",
        "AAAA1111-note-6.md",
    ]


def test_a_note_with_no_text_is_skipped_and_reported_not_written(tmp_path: Path) -> None:
    """Zotero's default note has no text; an empty ``.md`` file is worse than none."""
    data_directory = support.build_note_data_directory(tmp_path / "data")
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))

    report = manager.import_source("zotero")

    reference = reference_titled(manager, "On the Origin of Species")

    assert [line for line in report.warnings if "NOTE0007" in line] == [
        f"{reference.citation_key}: note NOTE0007: no text; skipped"
    ]
    assert report.record_warnings[reference.citation_key] == [
        f"{reference.citation_key}: note NOTE0007: no text; skipped"
    ]
    assert "AAAA1111-note-7.md" not in {
        Path(attachment.path).name for attachment in reference.attachments
    }
    written = [path for path in (tmp_path / "library").rglob("*.md")]
    assert len(written) == 6
    assert all(path.stat().st_size > 0 for path in written)


def test_a_note_is_a_managed_attachment_that_moves_with_its_record(tmp_path: Path) -> None:
    data_directory = support.build_note_data_directory(tmp_path / "data")
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))

    manager.import_source("zotero")

    reference = reference_titled(manager, "On the Origin of Species")
    note = attachment_named(reference, "AAAA1111-note.md")
    assert note.managed is True
    assert note.source == "zotero"
    assert (tmp_path / "library" / note.path).read_bytes() == b"First line.\n\nSecond line."
    before = Path(note.path)

    library = tmp_path / "library"
    reorganised = ReferenceManager(library, layout=DefaultLayout(library, pattern="{key}"))
    reorganised.organize()

    moved = reference_titled(reorganised, "On the Origin of Species")
    note_after = attachment_named(moved, "AAAA1111-note.md")
    assert Path(note_after.path).parent.name == moved.citation_key
    assert (library / note_after.path).read_bytes() == b"First line.\n\nSecond line."
    assert not (library / before).exists()


def test_a_second_note_with_the_same_text_adds_no_second_file(tmp_path: Path) -> None:
    """Identical bytes are one attachment, and the numbering counts the notes written."""
    data_directory = support.build_note_data_directory(tmp_path / "data")
    support.add_note(
        data_directory, 57, key="NOTE0008", parent_item_id=1, note=support.NOTE_HTML[50]
    )
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))

    report = manager.import_source("zotero")

    reference = reference_titled(manager, "On the Origin of Species")
    notes = sorted(
        Path(attachment.path).name
        for attachment in reference.attachments
        if Path(attachment.path).name.startswith("AAAA1111-note")
    )
    assert notes == [
        "AAAA1111-note-2.md",
        "AAAA1111-note-3.md",
        "AAAA1111-note-4.md",
        "AAAA1111-note-5.md",
        "AAAA1111-note-6.md",
        "AAAA1111-note.md",
    ]
    assert len(report.files) == 6


def test_a_trashed_note_is_not_written_and_not_reported(tmp_path: Path) -> None:
    """Zotero marks the trashed note itself; it is absent from the record and the report."""
    data_directory = support.build_note_data_directory(tmp_path / "data")
    support.trash(data_directory, 50)

    reading = ZoteroSource(data_directory).read()
    records, warnings = reading.records, reading.warnings

    files = note_files(record_titled(records, "On the Origin of Species"))
    # A trashed note occupies no position, so the next note written is still the first.
    assert files["AAAA1111-note.md"] == b"A *slanted* word and a **bold** one."
    assert "AAAA1111-note-5.md" in files, "the five surviving notes before the empty one"
    assert "AAAA1111-note-6.md" not in files
    # A trashed child is reported like any trashed item, and the note is not converted.
    assert "NOTE0001: in the trash; skipped" in warnings
    record = record_titled(records, "On the Origin of Species")
    assert record.warnings == ("note NOTE0007: no text; skipped",), (
        "a note's own line travels on its record, not on the reading"
    )


def test_an_empty_note_consumes_no_number(tmp_path: Path) -> None:
    """Zotero's default note is first in the fixture, and the first file is still the first."""
    data_directory = support.build_note_data_directory(tmp_path / "data")
    support.add_note(
        data_directory,
        30,
        key="NOTE0000",
        parent_item_id=1,
        note='<div class="zotero-note znv1"></div>',
    )

    records = ZoteroSource(data_directory).read().records

    files = note_files(record_titled(records, "On the Origin of Species"))
    assert files["AAAA1111-note.md"] == b"First line.\n\nSecond line."
    assert files["AAAA1111-note-2.md"] == b"A *slanted* word and a **bold** one."
    assert "AAAA1111-note-7.md" not in files
    assert (
        "note NOTE0000: no text; skipped"
        in record_titled(records, "On the Origin of Species").warnings
    )


def test_the_converter_is_a_declared_dependency_under_a_compatible_licence() -> None:
    """``markdownify`` converts the notes; MIT is this project's own licence."""
    pyproject = Path(__file__).parent.parent / "pyproject.toml"

    dependencies = tomllib.loads(pyproject.read_text(encoding="utf-8"))["project"]["dependencies"]

    assert "markdownify>=1.2,<2" in dependencies
    metadata = distribution("markdownify").metadata
    assert "License :: OSI Approved :: MIT License" in (metadata.get_all("Classifier") or [])
