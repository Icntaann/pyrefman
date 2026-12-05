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


def test_attaching_a_file_records_its_hash_and_source(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    paper = tmp_path / "widgets.pdf"
    paper.write_bytes(b"%PDF-1.4 widgets")

    attachment = manager.attach("smith2020", paper, source="download")

    assert attachment.sha256 == hashlib.sha256(paper.read_bytes()).hexdigest()
    assert attachment.source == "download"
    assert attachment.added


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
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    paper = tmp_path / "widgets.pdf"
    paper.write_bytes(b"%PDF-1.4 widgets")
    manager.attach("smith2020", paper)

    reopened = ReferenceManager(tmp_path)
    stored = reopened.find("widgets")[0]

    assert [attachment.path for attachment in stored.attachments] == [str(paper)]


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

    reorganized = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, pattern="{key}"))
    moves = reorganized.organize()

    assert len(moves) == 2
    assert sorted(path.parent.name for path in tmp_path.rglob(RECORD_NAME)) == [
        "doe2021",
        "smith2020",
    ]
    assert len(list(tmp_path.rglob(RECORD_NAME))) == 2, "no record may be duplicated by a move"


def test_the_holdings_are_unchanged_after_a_layout_switch(tmp_path: Path) -> None:
    first = ReferenceManager(tmp_path)
    first.add(WIDGETS, type="article-journal", key="smith2020")
    before = sorted(reference.id for reference in first.find("widgets"))

    reorganized = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, pattern="{key}"))
    reorganized.organize()

    assert sorted(reference.id for reference in reorganized.find("widgets")) == before


def test_the_record_on_disk_lists_the_attachment(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    paper = tmp_path / "widgets.pdf"
    paper.write_bytes(b"%PDF-1.4 widgets")

    manager.attach("smith2020", paper, source="download")

    document = yaml.safe_load(next(tmp_path.rglob(RECORD_NAME)).read_text(encoding="utf-8"))
    (attachment,) = document["custom"]["refman"]["attachments"]
    assert attachment["path"] == str(paper)
    assert attachment["source"] == "download"
    assert len(attachment["sha256"]) == 64
