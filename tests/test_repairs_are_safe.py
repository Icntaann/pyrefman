"""Repairs never overwrite, never touch unmanaged files, and are visible beforehand."""

from __future__ import annotations

from pathlib import Path

from pyrefman import ReferenceManager
from pyrefman.adapters import DefaultLayout
from pyrefman.core.importing import SourceFile, SourceReading, SourceRecord
from pyrefman.plugins import Registry

WIDGETS = {
    "title": "On Widgets",
    "author": [{"family": "Smith", "given": "Jane"}],
    "issued": {"date-parts": [[2020]]},
}


class _Source:
    """A Source that hands over one prepared, linked record."""

    name = "external"

    def __init__(self, record: SourceRecord) -> None:
        self._record = record

    def read(self) -> SourceReading:
        return SourceReading(records=(self._record,))


def test_a_collision_suffix_never_lands_on_an_occupied_name(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    for folder, body in (("one", b"first"), ("two", b"second"), ("three", b"third")):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "paper.pdf").write_bytes(body)
        manager.attach("smith2020", tmp_path / folder / "paper.pdf")

    stored = sorted(attachment.path for attachment in manager.find("widgets")[0].attachments)

    assert len(stored) == 3
    assert len(set(stored)) == 3, "three files, three names"
    (plain,) = [path for path in stored if path.endswith("/paper.pdf")]
    assert len(plain) > 0
    assert all("-" in path.rsplit("/", 1)[1] for path in stored if path != plain)


def test_normalized_attachment_names_do_not_overwrite_each_other(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    (tmp_path / "one").mkdir()
    (tmp_path / "two").mkdir()
    (tmp_path / "one" / "my paper.pdf").write_bytes(b"first")
    (tmp_path / "two" / "my paper.pdf").write_bytes(b"second")
    first = manager.attach("smith2020", tmp_path / "one" / "my paper.pdf")
    second = manager.attach("smith2020", tmp_path / "two" / "my paper.pdf")

    assert first.path.endswith("/my_paper.pdf")
    assert second.path != first.path
    assert (tmp_path / first.path).read_bytes() == b"first"
    assert (tmp_path / second.path).read_bytes() == b"second"


def test_merge_keeps_both_files_when_names_collide(tmp_path: Path) -> None:
    manager = ReferenceManager(
        tmp_path, layout=DefaultLayout(tmp_path, "{year}-{key}", rename_attachments=False)
    )
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.add(
        {"title": "Widgets, extended", "DOI": "10.1234/widgets"},
        type="article-journal",
        key="smith-extended",
    )
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    (tmp_path / "a" / "paper.pdf").write_bytes(b"from the survivor")
    (tmp_path / "b" / "paper.pdf").write_bytes(b"from the folded one")
    manager.attach("smith2020", tmp_path / "a" / "paper.pdf")
    manager.attach("smith-extended", tmp_path / "b" / "paper.pdf")

    manager.merge("smith2020", "smith-extended")

    bodies = {
        (tmp_path / attachment.path).read_bytes()
        for attachment in manager.find("widgets")[0].attachments
    }
    assert bodies == {b"from the survivor", b"from the folded one"}, "no file may be lost"


def test_an_unmanaged_attachment_is_never_moved(tmp_path: Path) -> None:
    external = tmp_path / "external.pdf"
    external.write_bytes(b"not copied by the library")
    registry = Registry()
    registry.register(
        "sources",
        _Source(
            SourceRecord(
                fields=WIDGETS,
                origin="external",
                key="smith2020",
                type="article-journal",
                files=(SourceFile(path=external, managed=False),),
            )
        ),
    )
    manager = ReferenceManager(tmp_path / "library", registry=registry)
    manager.import_source("external")

    manager.organize()

    assert external.exists(), "a file the library does not own stays where it lies"


def test_targeted_organize_leaves_an_unmanaged_attachment_alone(tmp_path: Path) -> None:
    external = tmp_path / "external.pdf"
    external.write_bytes(b"not copied by the library")
    registry = Registry()
    registry.register(
        "sources",
        _Source(
            SourceRecord(
                fields=WIDGETS,
                origin="external",
                key="smith2020",
                type="article-journal",
                files=(SourceFile(path=external, managed=False),),
            )
        ),
    )
    library = tmp_path / "library"
    manager = ReferenceManager(library, registry=registry)
    manager.import_source("external")
    other = ReferenceManager(library, registry=Registry())
    other.add(
        {"title": "Widgets at Scale", "author": [{"family": "Doe", "given": "John"}]},
        type="article-journal",
        key="doe2021",
    )
    reorganized = ReferenceManager(
        library, layout=DefaultLayout(library, pattern="{key}"), registry=Registry()
    )

    report = reorganized.organize(key="smith2020")

    assert report.moved == 1
    assert external.exists(), "a file the library does not own stays where it lies"
    assert reorganized.find("smith2020")[0].attachments[0].path == str(external)


def test_the_dry_run_shows_attachment_renames_too(tmp_path: Path) -> None:
    first = ReferenceManager(
        tmp_path, layout=DefaultLayout(tmp_path, "{year}-{key}", attachment_pattern="{key}{ext}")
    )
    first.add(WIDGETS, type="article-journal", key="smith2020")
    pdf = tmp_path / "widgets.pdf"
    pdf.write_bytes(b"%PDF")
    first.attach("smith2020", pdf)

    second = ReferenceManager(
        tmp_path,
        layout=DefaultLayout(tmp_path, "{year}-{key}", attachment_pattern="{year}-{key}{ext}"),
    )
    plan = second.organize(dry_run=True)

    assert [(move.old.name, move.new.name) for move in plan.renames] == [
        ("smith2020.pdf", "2020-smith2020.pdf")
    ]
    assert (tmp_path / "2020-smith2020" / "smith2020.pdf").exists(), "a plan moves nothing"
