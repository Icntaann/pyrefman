"""BibTeX details that only show up when the file was written by someone else."""

from __future__ import annotations

from pathlib import Path

import bibtexparser

from pyrefman import ReferenceManager


def write(tmp_path: Path, body: str, name: str = "in.bib") -> Path:
    path = tmp_path / name
    path.write_text(body, encoding="utf-8")
    return path


def test_field_names_are_case_insensitive(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library")

    manager.import_from(
        write(tmp_path, "@article{smith2020,\n AUTHOR = {Smith, Jane},\n Year = {2020}\n}\n")
    )

    reference = manager.find("smith2020")[0]
    assert reference.authors() == ["Smith"]
    assert reference.year == "2020"


def test_a_braced_corporate_author_stays_one_name(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library")

    manager.import_from(
        write(
            tmp_path, "@misc{bn2001,\n  title = {A Report},\n  author = {{Barnes and Noble}}\n}\n"
        )
    )

    assert manager.find("bn2001")[0].fields["author"] == [{"literal": "Barnes and Noble"}]


def test_export_uses_the_entry_type_that_matches(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library")
    manager.add({"title": "A Book"}, type="book", key="book2020")
    manager.add({"title": "A Thesis"}, type="thesis", key="thesis2020")
    manager.add({"title": "A Paper"}, type="article-journal", key="paper2020")
    manager.add({"title": "A Chapter"}, type="chapter", key="chapter2020")

    written = manager.export_to(tmp_path / "out.bib")

    types = {entry.key: entry.entry_type for entry in bibtexparser.parse_file(str(written)).entries}
    assert types == {
        "book2020": "book",
        "thesis2020": "thesis",
        "paper2020": "article",
        "chapter2020": "inbook",
    }


def test_export_names_the_container_by_entry_type(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library")
    manager.add(
        {"title": "A Paper", "container-title": "Journal of Widgets"},
        type="article-journal",
        key="paper2020",
    )
    manager.add(
        {"title": "A Chapter", "container-title": "Collected Widgets"},
        type="chapter",
        key="chapter2020",
    )

    written = manager.export_to(tmp_path / "out.bib")

    fields = {
        entry.key: {field.key for field in entry.fields}
        for entry in bibtexparser.parse_file(str(written)).entries
    }
    assert "journaltitle" in fields["paper2020"]
    assert "booktitle" in fields["chapter2020"]


def test_an_unusable_key_costs_the_key_not_the_entry(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library")

    report = manager.import_from(
        write(
            tmp_path,
            "@article{../../evil,\n  title = {On Widgets},\n  author = {Smith, Jane},\n  year = {2020}\n}\n",
        )
    )

    assert len(report.added) == 1, "the entry is still imported"
    assert any("invalid citation key" in warning for warning in report.warnings)
    assert manager.find("widgets"), "it landed under a generated key"
    assert not (tmp_path / "evil").exists()
