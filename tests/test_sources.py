"""A Source hands a whole library to the core through the ordinary accept path.

Three seams are tested elsewhere (the Zotero reader against a synthetic database, the
model against its own round trip); this module is the first one: a fake Source against the
real repository and layout. It covers the contract, attachment placement, managed versus
unmanaged files, collections and the report.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from pyrefman import ReferenceManager
from pyrefman.core.importing import SourceFile, SourceRecord
from pyrefman.plugins import Registry

WIDGETS = {
    "title": "On Widgets",
    "author": [{"family": "Smith", "given": "Jane"}],
    "issued": {"date-parts": [[2020]]},
}


@dataclass
class FakeSource:
    """A Source that hands over exactly the records a test prepared."""

    name: str = "fake"
    records: list[SourceRecord] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def read(self) -> tuple[list[SourceRecord], list[str]]:
        return list(self.records), list(self.warnings)


def manager_for_source(tmp_path: Path, source: FakeSource) -> ReferenceManager:
    registry = Registry()
    registry.register("sources", source)
    return ReferenceManager(tmp_path / "library", registry=registry)


def test_a_source_record_and_its_file_are_imported_and_named(tmp_path: Path) -> None:
    paper = tmp_path / "widgets.pdf"
    paper.write_bytes(b"%PDF widgets")
    source = FakeSource(
        records=[
            SourceRecord(
                fields=WIDGETS,
                source="fake",
                key="smith2020",
                type="article-journal",
                files=(SourceFile(path=paper),),
            )
        ]
    )
    manager = manager_for_source(tmp_path, source)

    report = manager.import_source("fake")

    (reference,) = manager.find("")
    assert reference.citation_key == "smith2020"
    assert reference.type == "article-journal"
    (attachment,) = reference.attachments
    assert attachment.managed is True
    assert (tmp_path / "library" / attachment.path).read_bytes() == b"%PDF widgets"
    assert report.files == [attachment.path]
    assert report.added == [reference.id]
    assert report.merged == []
    assert report.source is None
    assert report.source_name == "fake"
