"""A Zotero note becomes a Markdown attachment of the record it hangs on.

The note's HTML is converted with ``markdownify`` and handed to the import as a
:class:`~pyrefman.core.importing.SourceFile` whose bytes are already the Markdown, so the
file travels with its record like any stored attachment. Every expected string below is the
literal output of ``markdownify`` 1.2.4 for the fixture's HTML with its default options.
"""

from __future__ import annotations

from pathlib import Path

import zotero_support as support
from pyrefman_zotero import ZoteroSource


def attachment_named(reference, name: str):
    """The one attachment whose stored path ends in this file name."""
    return next(
        attachment for attachment in reference.attachments if Path(attachment.path).name == name
    )


def record_titled(records, title: str):
    """The one record carrying this title."""
    return next(record for record in records if record.fields["title"] == title)


def note_files(record) -> dict[str, bytes]:
    """The Markdown files of one Source record, by file name."""
    return {
        source_file.name: source_file.content or b""
        for source_file in record.files
        if source_file.name.endswith(".md")
    }


def test_a_note_with_two_paragraphs_becomes_a_markdown_file(tmp_path: Path) -> None:
    data_directory = support.build_note_data_directory(tmp_path / "data")

    records, _ = ZoteroSource(data_directory).read()

    record = record_titled(records, "On the Origin of Species")
    assert note_files(record)["AAAA1111-note.md"] == b"First line.\n\nSecond line."
