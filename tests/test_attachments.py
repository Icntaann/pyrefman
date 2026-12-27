"""Attachments carry their hash; the layout decides where a record sits."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
import yaml

from pyrefman import ReferenceManager
from pyrefman.adapters import RECORD_NAME, DefaultLayout

WIDGETS = {
    "title": "On Widgets",
    "author": [{"family": "Smith", "given": "Jane"}],
    "issued": {"date-parts": [[2020]]},
}


def test_attaching_a_file_records_its_hash_and_origin(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    paper = tmp_path / "widgets.pdf"
    paper.write_bytes(b"%PDF-1.4 widgets")

    attachment = manager.attach("smith2020", paper, origin="download")

    assert attachment.sha256 == hashlib.sha256(paper.read_bytes()).hexdigest()
    assert attachment.origin == "download"
    assert attachment.added


def test_an_attachment_is_copied_into_the_record_directory(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, "{year}-{key}"))
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    paper = tmp_path / "widgets.pdf"
    paper.write_bytes(b"%PDF-1.4 widgets")

    attachment = manager.attach("smith2020", paper)

    assert attachment.path == "2020-smith2020/widgets.pdf", "the file keeps its own name"
    assert attachment.managed is True
    assert (tmp_path / attachment.path).read_bytes() == paper.read_bytes()
    assert paper.exists(), "the source file is copied, not moved"


def test_an_attachment_name_is_normalized_to_one_safe_file_name(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, "{year}-{key}"))
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    paper = tmp_path / "my paper.pdf"
    paper.write_bytes(b"%PDF-1.4 widgets")

    attachment = manager.attach("smith2020", paper)

    assert attachment.path == "2020-smith2020/my_paper.pdf"
    assert (tmp_path / attachment.path).read_bytes() == paper.read_bytes()
    assert paper.exists(), "the source file keeps its own name"


def test_dots_in_an_attachment_name_survive_normalization(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, "{year}-{key}"))
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    paper = tmp_path / "widgets.review.v2.pdf"
    paper.write_bytes(b"%PDF-1.4 widgets")

    attachment = manager.attach("smith2020", paper)

    assert attachment.path == "2020-smith2020/widgets.review.v2.pdf"


def test_the_same_file_is_attached_only_once(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    paper = tmp_path / "widgets.pdf"
    paper.write_bytes(b"%PDF-1.4 widgets")
    copy = tmp_path / "widgets-copy.pdf"
    copy.write_bytes(b"%PDF-1.4 widgets")

    first = manager.attach("smith2020", paper)
    second = manager.attach("smith2020", copy)

    assert first == second
    stored = manager.find("widgets")[0]
    assert len(stored.attachments) == 1, "identical bytes are one attachment"


def test_an_attachment_survives_a_reopen(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, "{year}-{key}"))
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    paper = tmp_path / "widgets.pdf"
    paper.write_bytes(b"%PDF-1.4 widgets")
    manager.attach("smith2020", paper)

    reopened = ReferenceManager(tmp_path)
    stored = reopened.find("widgets")[0]

    assert [attachment.path for attachment in stored.attachments] == ["2020-smith2020/widgets.pdf"]


def test_an_unknown_attachment_field_does_not_cost_the_record(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    record = next(tmp_path.rglob(RECORD_NAME))
    document = yaml.safe_load(record.read_text(encoding="utf-8"))
    document["custom"]["refman"]["attachments"] = [
        {"path": "widgets.pdf", "sha256": "abc", "added": "2026-01-01", "tool": "zotero"}
    ]
    record.write_text(yaml.safe_dump(document), encoding="utf-8")

    reopened = ReferenceManager(tmp_path)

    assert reopened.find("widgets"), "a foreign attachment field must not drop the record"
    assert reopened.find("widgets")[0].attachments[0].path == "widgets.pdf"


def test_attaching_to_an_unknown_key_is_refused(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    paper = tmp_path / "widgets.pdf"
    paper.write_bytes(b"x")

    with pytest.raises(KeyError):
        manager.attach("nope", paper)


def test_a_layout_plugin_decides_where_the_record_lands(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, pattern="records/{key}"))

    manager.add(WIDGETS, type="article-journal", key="smith2020")

    written = list(tmp_path.rglob(RECORD_NAME))
    assert written[0].parent == tmp_path / "records" / "smith2020"


def test_organizing_moves_records_onto_a_new_layout(tmp_path: Path) -> None:
    first = ReferenceManager(tmp_path)
    first.add(WIDGETS, type="article-journal", key="smith2020")
    first.add(
        {"title": "Widgets at Scale", "author": [{"family": "Doe", "given": "John"}]},
        type="article-journal",
        key="doe2021",
    )

    reorganised = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, pattern="{key}"))
    report = reorganised.organize()

    assert report.moved == 2
    assert sorted(path.parent.name for path in tmp_path.rglob(RECORD_NAME)) == [
        "doe2021",
        "smith2020",
    ]
    assert len(list(tmp_path.rglob(RECORD_NAME))) == 2, "a move must not duplicate a record"


def test_organizing_keeps_every_reference_and_its_attachments(tmp_path: Path) -> None:
    first = ReferenceManager(tmp_path)
    created = first.add(WIDGETS, type="article-journal", key="smith2020")
    paper = tmp_path / "widgets.pdf"
    paper.write_bytes(b"%PDF-1.4 widgets")
    first.attach("smith2020", paper)

    reorganised = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, pattern="{key}"))
    reorganised.organize()

    found = reorganised.find("widgets")
    assert [reference.id for reference in found] == [created.id]
    assert [attachment.path for attachment in found[0].attachments] == ["smith2020/widgets.pdf"]


def test_the_record_on_disk_lists_the_attachment(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, "{year}-{key}"))
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    paper = tmp_path / "widgets.pdf"
    paper.write_bytes(b"%PDF-1.4 widgets")

    manager.attach("smith2020", paper, origin="download")

    document = yaml.safe_load(next(tmp_path.rglob(RECORD_NAME)).read_text(encoding="utf-8"))
    (attachment,) = document["custom"]["refman"]["attachments"]
    assert attachment["path"] == "2020-smith2020/widgets.pdf"
    assert attachment["origin"] == "download"
    assert len(attachment["sha256"]) == 64
