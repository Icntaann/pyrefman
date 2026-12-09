"""A Source hands a whole library to the core through the ordinary accept path.

Three seams are tested elsewhere (the Zotero reader against a synthetic database, the
model against its own round trip); this module is the first one: a fake Source against the
real repository and layout. It covers the contract, attachment placement, managed versus
unmanaged files, collections and the report.
"""

from __future__ import annotations

import hashlib
from collections.abc import Generator
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from support import FakeEntryPoint

from pyrefman import ReferenceManager
from pyrefman.core.importing import SourceFile, SourceReading, SourceRecord
from pyrefman.plugins import GROUPS, Registry
from pyrefman.ports import Source

WIDGETS = {
    "title": "On Widgets",
    "author": [{"family": "Smith", "given": "Jane"}],
    "issued": {"date-parts": [[2020]]},
}


@dataclass
class FakeSource:
    """A Source that returns exactly the reading a test prepared."""

    name: str = "fake"
    records: list[SourceRecord] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def read(self) -> SourceReading:
        return SourceReading(records=tuple(self.records), warnings=tuple(self.warnings))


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


def test_the_fake_source_satisfies_the_protocol() -> None:
    assert isinstance(FakeSource(), Source)


def test_a_source_returns_its_reading_instead_of_yielding_records() -> None:
    record = SourceRecord(fields=WIDGETS, source="fake", key="smith2020")

    reading = FakeSource(records=[record], warnings=["3 items skipped"]).read()

    assert reading.records == (record,)
    assert reading.warnings == ("3 items skipped",)


def test_a_warning_about_one_record_is_prefixed_with_its_key_and_indexed(
    tmp_path: Path,
) -> None:
    manager = manager_for_source(
        tmp_path,
        FakeSource(
            records=[
                SourceRecord(
                    fields=WIDGETS,
                    source="fake",
                    key="smith2020",
                    warnings=("attachment STOR0001: file missing (paper.pdf)",),
                )
            ]
        ),
    )

    report = manager.import_source("fake")

    assert report.warnings == ["smith2020: attachment STOR0001: file missing (paper.pdf)"]
    assert report.record_warnings == {
        "smith2020": ["smith2020: attachment STOR0001: file missing (paper.pdf)"]
    }


def test_a_warning_that_belongs_to_no_record_names_no_key(tmp_path: Path) -> None:
    manager = manager_for_source(tmp_path, FakeSource(warnings=["3 items skipped: 1 in the trash"]))

    report = manager.import_source("fake")

    assert report.warnings == ["3 items skipped: 1 in the trash"]
    assert report.record_warnings == {}


def test_a_source_that_reads_nothing_reports_an_empty_report(tmp_path: Path) -> None:
    report = manager_for_source(tmp_path, FakeSource()).import_source("fake")

    assert (report.added, report.warnings, report.record_warnings) == ([], [], {})


def test_a_source_record_whose_key_cannot_be_used_is_reported_under_the_new_key(
    tmp_path: Path,
) -> None:
    manager = manager_for_source(
        tmp_path,
        FakeSource(
            records=[
                SourceRecord(
                    fields=WIDGETS,
                    source="fake",
                    key="a/b",
                    warnings=("attachment STOR0003: file missing (paper.pdf)",),
                )
            ]
        ),
    )

    report = manager.import_source("fake")

    (reference,) = manager.find("")
    assert reference.citation_key != "a/b"
    assert report.record_warnings[reference.citation_key] == report.warnings
    assert "a/b" in report.warnings[0], "the key that was refused is still named"
    assert report.warnings[1] == (
        f"{reference.citation_key}: attachment STOR0003: file missing (paper.pdf)"
    )


def test_a_renamed_key_is_the_one_the_warning_is_prefixed_with(tmp_path: Path) -> None:
    registry = Registry()
    registry.register(
        "sources",
        FakeSource(
            name="first",
            records=[SourceRecord(fields=WIDGETS, source="fake", key="smith2020")],
        ),
    )
    registry.register(
        "sources",
        FakeSource(
            name="second",
            records=[
                SourceRecord(
                    fields={
                        "title": "On Gears",
                        "author": [{"family": "Smith", "given": "Jane"}],
                        "issued": {"date-parts": [[2021]]},
                    },
                    source="fake",
                    key="smith2020",
                    warnings=("attachment GEAR0001: file missing (gears.pdf)",),
                )
            ],
        ),
    )
    manager = ReferenceManager(tmp_path / "library", registry=registry)
    manager.import_source("first")

    report = manager.import_source("second")

    assert report.added, "the second work is a record of its own, not a merge"
    assert report.record_warnings == {
        "smith2020a": ["smith2020a: attachment GEAR0001: file missing (gears.pdf)"]
    }


def test_a_second_run_adds_nothing_and_says_so(tmp_path: Path) -> None:
    paper = tmp_path / "widgets.pdf"
    paper.write_bytes(b"%PDF widgets")
    manager = manager_for_source(
        tmp_path,
        FakeSource(
            records=[
                SourceRecord(
                    fields=WIDGETS,
                    source="fake",
                    key="smith2020",
                    type="article-journal",
                    files=(SourceFile(path=paper),),
                )
            ]
        ),
    )
    manager.import_source("fake")
    (first,) = manager.find("")

    report = manager.import_source("fake")

    assert report.added == []
    assert report.merged == [first.id]
    assert len(manager.find("")) == 1
    assert len(manager.find("smith2020")[0].attachments) == 1, "the bytes were not copied twice"


def test_collections_supplied_by_the_source_are_stored(tmp_path: Path) -> None:
    manager = manager_for_source(
        tmp_path,
        FakeSource(
            records=[
                SourceRecord(
                    fields=WIDGETS,
                    source="fake",
                    key="smith2020",
                    type="article-journal",
                    collections=("Konferenzen/2024", "Leseliste"),
                )
            ]
        ),
    )

    manager.import_source("fake")

    (reference,) = manager.find("")
    assert reference.collections == ["Konferenzen/2024", "Leseliste"]


def test_ignore_drops_every_collection_before_the_record_is_accepted(tmp_path: Path) -> None:
    manager = manager_for_source(
        tmp_path,
        FakeSource(
            records=[
                SourceRecord(
                    fields=WIDGETS,
                    source="fake",
                    key="smith2020",
                    type="article-journal",
                    collections=("Konferenzen/2024",),
                )
            ]
        ),
    )

    report = manager.import_source("fake", collections="ignore")

    (reference,) = manager.find("")
    assert reference.collections == []
    assert report.warnings == ["smith2020: 1 collection dropped"]
    assert report.record_warnings == {"smith2020": ["smith2020: 1 collection dropped"]}


def test_an_unknown_source_name_lists_the_known_ones(tmp_path: Path) -> None:
    manager = manager_for_source(tmp_path, FakeSource())

    with pytest.raises(ValueError, match="no source named 'nope'") as raised:
        manager.import_source("nope")

    assert "fake" in str(raised.value)


def test_a_source_answers_to_its_own_name_not_the_entry_point_name(tmp_path: Path) -> None:
    def loader(group: str) -> list[FakeEntryPoint]:
        if group != GROUPS["sources"]:
            return []
        return [FakeEntryPoint("alias", FakeSource)]

    registry = Registry().discover(loader=loader)
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    assert manager.import_source("fake").added == []
    with pytest.raises(ValueError, match="no source named 'alias'") as raised:
        manager.import_source("alias")
    assert "fake" in str(raised.value)


def test_a_source_that_raises_while_reading_leaves_nothing_behind(tmp_path: Path) -> None:
    class ExplodingSource:
        name = "exploding"

        def read(self) -> SourceReading:
            raise RuntimeError("database is locked")

    registry = Registry()
    registry.register("sources", ExplodingSource())
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    with pytest.raises(RuntimeError, match="database is locked"):
        manager.import_source("exploding")

    assert manager.find("") == []
    written = list((tmp_path / "library").rglob("*")) if (tmp_path / "library").exists() else []
    assert written == []


def test_a_reading_that_raises_mid_iteration_leaves_nothing_behind(tmp_path: Path) -> None:
    def records() -> Generator[SourceRecord]:
        yield SourceRecord(fields=WIDGETS, source="exploding", key="smith2020")
        raise RuntimeError("database is locked")

    class ExplodingSource:
        name = "exploding"

        def read(self) -> SourceReading:
            # A plugin that ignores the annotation and hands back a generator: the core
            # must materialise it before it accepts anything.
            return SourceReading(records=records(), warnings=())  # type: ignore[arg-type]

    registry = Registry()
    registry.register("sources", ExplodingSource())
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    with pytest.raises(RuntimeError, match="database is locked"):
        manager.import_source("exploding")

    assert manager.find("") == []
    written = list((tmp_path / "library").rglob("*")) if (tmp_path / "library").exists() else []
    assert written == []


def test_bytes_become_a_managed_document_under_their_own_name(tmp_path: Path) -> None:
    manager = manager_for_source(
        tmp_path,
        FakeSource(
            records=[
                SourceRecord(
                    fields={"title": "ABCD1234-note.md"},
                    source="fake",
                    key="note2020",
                    type="document",
                    files=(SourceFile(name="ABCD1234-note.md", content=b"# A note\n"),),
                )
            ]
        ),
    )

    report = manager.import_source("fake")

    (reference,) = manager.find("")
    assert reference.type == "document"
    (attachment,) = reference.attachments
    assert attachment.managed is True
    assert Path(attachment.path).name == "ABCD1234-note.md"
    assert (tmp_path / "library" / attachment.path).read_bytes() == b"# A note\n"
    assert report.files == [attachment.path]


def test_a_path_file_can_be_stored_under_a_chosen_name(tmp_path: Path) -> None:
    paper = tmp_path / "download.pdf"
    paper.write_bytes(b"%PDF stored")
    manager = manager_for_source(
        tmp_path,
        FakeSource(
            records=[
                SourceRecord(
                    fields=WIDGETS,
                    source="fake",
                    key="smith2020",
                    type="article-journal",
                    files=(SourceFile(path=paper, name="smith2020-paper.pdf"),),
                )
            ]
        ),
    )

    manager.import_source("fake")

    (attachment,) = manager.find("smith2020")[0].attachments
    assert Path(attachment.path).name == "smith2020-paper.pdf"
    assert (tmp_path / "library" / attachment.path).read_bytes() == b"%PDF stored"


def test_a_missing_file_is_reported_and_the_record_still_imports(tmp_path: Path) -> None:
    manager = manager_for_source(
        tmp_path,
        FakeSource(
            records=[
                SourceRecord(
                    fields=WIDGETS,
                    source="fake",
                    key="smith2020",
                    type="article-journal",
                    files=(SourceFile(path=tmp_path / "gone.pdf"),),
                )
            ]
        ),
    )

    report = manager.import_source("fake")

    (reference,) = manager.find("")
    assert reference.citation_key == "smith2020"
    assert reference.attachments == []
    assert report.added == [reference.id]
    assert any("gone.pdf" in warning for warning in report.warnings), report.warnings
    assert report.record_warnings["smith2020"] == report.warnings, (
        "a file that cannot be placed is indexed under its record"
    )


def test_a_linked_file_stays_where_it_lies_and_is_recorded_unmanaged(tmp_path: Path) -> None:
    external = tmp_path / "external" / "linked.pdf"
    external.parent.mkdir()
    external.write_bytes(b"linked bytes")
    manager = manager_for_source(
        tmp_path,
        FakeSource(
            records=[
                SourceRecord(
                    fields=WIDGETS,
                    source="fake",
                    key="smith2020",
                    type="article-journal",
                    files=(SourceFile(path=external, managed=False),),
                )
            ]
        ),
    )

    manager.import_source("fake")
    manager.organize()

    (attachment,) = manager.find("smith2020")[0].attachments
    assert attachment.managed is False
    assert Path(attachment.path) == external.resolve()
    assert attachment.sha256 == hashlib.sha256(b"linked bytes").hexdigest()
    assert external.exists(), "organising never moves a file the library does not own"


def test_a_file_record_is_counted_separately_from_the_items_a_source_imports(
    tmp_path: Path,
) -> None:
    manager = manager_for_source(
        tmp_path,
        FakeSource(
            records=[
                SourceRecord(
                    fields=WIDGETS, source="fake", key="smith2020", type="article-journal"
                ),
                SourceRecord(
                    fields={"title": "paper.pdf"},
                    source="fake",
                    key="",
                    type="document",
                    file_record=True,
                ),
            ]
        ),
    )

    report = manager.import_source("fake")

    (item,) = manager.find("smith2020")
    (file_record,) = manager.find("paper.pdf")
    assert file_record.type == "document"
    assert file_record.citation_key == "anon"
    assert report.added == [item.id, file_record.id]
    assert report.file_records == [file_record.id]
    assert report.merged == []


def test_a_file_record_that_folds_into_a_known_one_is_not_counted_as_created(
    tmp_path: Path,
) -> None:
    source = FakeSource(
        records=[
            SourceRecord(
                fields={"title": "paper.pdf"},
                source="fake",
                key="",
                type="document",
                file_record=True,
            )
        ]
    )
    manager = manager_for_source(tmp_path, source)
    first = manager.import_source("fake")
    (created,) = manager.find("paper.pdf")

    second = manager.import_source("fake")

    assert first.file_records == [created.id]
    assert second.added == []
    assert second.merged == [created.id]
    assert second.file_records == []


def test_a_registry_without_a_source_lists_an_empty_group_and_warns_about_nothing(
    tmp_path: Path,
) -> None:
    registry = Registry()
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    assert registry.of("sources") == {}
    assert manager.plugin_warnings == []
