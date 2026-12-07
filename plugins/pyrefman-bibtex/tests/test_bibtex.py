"""BibTeX goes in and comes back out with the same keys, types and core fields."""

from __future__ import annotations

from pathlib import Path

import bibtexparser
from pyrefman_bibtex import entries_from_text

from pyrefman import ReferenceManager

BIB = """@article{smith2020,
  title = {On Widgets},
  author = {Smith, Jane and Doe, John},
  journal = {Journal of Widgets},
  year = {2020},
  doi = {10.1234/widgets}
}

@inproceedings{doe2021,
  title = {Widgets at Scale},
  author = {Doe, John},
  booktitle = {Proc. WidgetConf},
  year = {2021}
}
"""


def write_bib(tmp_path: Path, text: str = BIB) -> Path:
    path = tmp_path / "inbox.bib"
    path.write_text(text, encoding="utf-8")
    return path


def test_a_bib_file_imports_every_entry(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library")

    report = manager.import_from(write_bib(tmp_path))

    assert len(report.added) == 2
    assert not report.warnings
    assert sorted(reference.citation_key for reference in manager.find("widgets")) == [
        "doe2021",
        "smith2020",
    ]


def test_bibtex_types_map_onto_csl_types(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library")

    manager.import_from(write_bib(tmp_path))

    types = {reference.citation_key: reference.type for reference in manager.find("widgets")}
    assert types == {"smith2020": "article-journal", "doe2021": "paper-conference"}


def test_an_unknown_type_falls_back_and_warns(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library")

    report = manager.import_from(
        write_bib(tmp_path, "@weirdtype{odd2022,\n  title = {Odd One}\n}\n")
    )

    stored = manager.find("odd2022")[0]
    assert stored.type == "article"
    assert any("weirdtype" in warning for warning in report.warnings)


def test_author_lists_become_csl_names(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library")

    manager.import_from(write_bib(tmp_path))

    authors = manager.find("smith2020")[0].fields["author"]
    assert authors == [
        {"family": "Smith", "given": "Jane"},
        {"family": "Doe", "given": "John"},
    ]


def test_export_writes_the_current_keys(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library")
    manager.import_from(write_bib(tmp_path))
    manager.rename("smith2020", "smith-widgets-2020")

    written = manager.export_to(tmp_path / "out.bib")

    keys = [entry.key for entry in bibtexparser.parse_file(str(written)).entries]
    assert sorted(keys) == ["doe2021", "smith-widgets-2020"]


def test_a_round_trip_preserves_identity_type_key_title_and_doi(tmp_path: Path) -> None:
    first = ReferenceManager(tmp_path / "first")
    first.import_from(write_bib(tmp_path))
    original = first.find("smith2020")[0]

    exported = first.export_to(tmp_path / "out.bib")
    second = ReferenceManager(tmp_path / "second")
    second.import_from(exported)
    imported = second.find("smith2020")[0]

    assert imported.id != original.id, "a new library mints a new identity"
    assert imported.citation_key == original.citation_key
    assert imported.type == original.type
    assert imported.title == original.title
    assert imported.authors() == original.authors()
    assert imported.year == original.year
    assert imported.fields["DOI"] == original.fields["DOI"]


def test_importing_the_same_file_twice_adds_nothing(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library")
    source = write_bib(tmp_path)
    manager.import_from(source)

    second = manager.import_from(source)

    assert second.added == []
    assert len(second.merged) == 2
    assert len(manager.find("widgets")) == 2


def test_an_unknown_extension_is_refused(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library")
    stray = tmp_path / "notes.dat"
    stray.write_text("hello", encoding="utf-8")

    try:
        manager.import_from(stray)
    except ValueError as error:
        assert "no importer" in str(error)
    else:
        raise AssertionError("expected a ValueError")


def test_text_is_parsed_without_touching_a_file() -> None:
    """A resolver that receives BibTeX over the network can reuse the format work."""
    entries, warnings = entries_from_text("@article{k, title={X}, year={2020}}")

    assert warnings == []
    assert [entry.key for entry in entries] == ["k"]
    assert entries[0].type == "article-journal"
    assert entries[0].fields["title"] == "X"
