"""Attachments are the library's files: copied in, moved with the record, removed with it."""

from __future__ import annotations

from pathlib import Path

import pytest

from pyrefman import ReferenceManager
from pyrefman.adapters import DefaultLayout

WIDGETS = {
    "title": "On Widgets",
    "author": [{"family": "Smith", "given": "Jane"}],
    "issued": {"date-parts": [[2020]]},
}


def paper(tmp_path: Path, name: str = "widgets.pdf", body: bytes = b"%PDF widgets") -> Path:
    path = tmp_path / name
    path.write_bytes(body)
    return path


def test_a_renamed_key_takes_the_attachment_along(tmp_path: Path) -> None:
    # A key-derived layout must move the files when the key changes; the default layout
    # derives from the identity and has nothing to move.
    manager = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, "{year}-{key}"))
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    attachment = manager.attach("smith2020", paper(tmp_path))

    manager.rename("smith2020", "smith-widgets-2020")

    moved = manager.find("smith-widgets-2020")[0].attachments[0]
    assert moved.path == "2020-smith-widgets-2020/widgets.pdf", "name follows the pattern"
    assert (tmp_path / moved.path).exists(), "the file moved with the record"
    assert not (tmp_path / attachment.path).exists()


def test_deleting_a_reference_in_merge_removes_its_file(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.add(
        {"title": "Widgets, extended", "DOI": "10.1234/widgets"},
        type="article-journal",
        key="smith-extended",
    )
    manager.attach("smith-extended", paper(tmp_path))
    doomed = tmp_path / "2020-smith-extended"

    manager.merge("smith2020", "smith-extended")

    assert not doomed.exists(), "the folded record's directory is gone"


def test_a_file_named_like_the_record_is_refused(tmp_path: Path) -> None:
    manager = ReferenceManager(
        tmp_path, layout=DefaultLayout(tmp_path, "{year}-{key}", rename_attachments=False)
    )
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    impostor = tmp_path / "refman.csl.yaml"
    impostor.write_bytes(b"not a record")

    with pytest.raises(ValueError, match="library's own file"):
        manager.attach("smith2020", impostor)


def test_two_files_with_one_name_get_a_hash_suffix(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    (tmp_path / "one").mkdir()
    (tmp_path / "two").mkdir()
    first = manager.attach("smith2020", paper(tmp_path / "one", "paper.pdf", b"first"))
    second = manager.attach("smith2020", paper(tmp_path / "two", "paper.pdf", b"second"))

    assert first.path != second.path
    assert second.path.endswith(".pdf")
    assert "-" in Path(second.path).stem, "collision broken by the hash"
    assert (tmp_path / first.path).read_bytes() == b"first"
    assert (tmp_path / second.path).read_bytes() == b"second"


def test_the_original_name_can_be_kept(tmp_path: Path) -> None:
    manager = ReferenceManager(
        tmp_path, layout=DefaultLayout(tmp_path, "{year}-{key}", rename_attachments=False)
    )
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    attachment = manager.attach("smith2020", paper(tmp_path))

    assert attachment.path == "2020-smith2020/widgets.pdf"


def test_the_attachment_pattern_may_be_a_callable(tmp_path: Path) -> None:
    layout = DefaultLayout(
        tmp_path,
        "{year}-{key}",
        attachment_pattern=lambda key, original, ext, **_: f"{key}-{original}{ext}",
    )
    manager = ReferenceManager(tmp_path, layout=layout)
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    attachment = manager.attach("smith2020", paper(tmp_path))

    assert attachment.path == "2020-smith2020/smith2020-widgets.pdf"


def test_the_directory_pattern_may_be_a_callable(tmp_path: Path) -> None:
    layout = DefaultLayout(tmp_path, pattern=lambda key, **_: f"by-key/{key}")
    manager = ReferenceManager(tmp_path, layout=layout)

    manager.add(WIDGETS, type="article-journal", key="smith2020")

    assert (tmp_path / "by-key" / "smith2020" / "refman.csl.yaml").exists()


def test_a_key_pattern_string_is_accepted(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, key_fn="{family}{year}")

    reference = manager.add(WIDGETS, type="article-journal")

    assert reference is not None
    assert reference.citation_key == "smith2020"


def test_a_pattern_with_an_unknown_field_says_so(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, key_fn="{surname}{year}")

    with pytest.raises(ValueError, match="surname"):
        manager.add(WIDGETS, type="article-journal")


def test_merging_takes_the_folded_attachments_along(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, "{year}-{key}"))
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.add(
        {"title": "Widgets, extended", "DOI": "10.1234/widgets"},
        type="article-journal",
        key="smith-extended",
    )
    manager.attach("smith-extended", paper(tmp_path))

    manager.merge("smith2020", "smith-extended")

    survivor = manager.find("widgets")[0]
    (attachment,) = survivor.attachments
    assert attachment.managed is True
    assert (tmp_path / attachment.path).exists(), "the file survived the fold"
    assert attachment.path.startswith("2020-smith2020/")
