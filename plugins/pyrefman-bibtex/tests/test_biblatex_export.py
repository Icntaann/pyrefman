"""The exporter writes BibLaTeX, so a BibLaTeX entry comes back unchanged."""

from __future__ import annotations

from pathlib import Path

import bibtexparser

from pyrefman import ReferenceManager


def write(tmp_path: Path, body: str, name: str = "in.bib") -> Path:
    path = tmp_path / name
    path.write_text(body, encoding="utf-8")
    return path


def exported_fields(tmp_path: Path, manager: ReferenceManager, name: str = "out.bib") -> dict:
    """The written file as ``{key: {field: value}}``, read back by ``bibtexparser``."""
    written = manager.export_to(tmp_path / name)
    return {
        entry.key: {field.key: str(field.value) for field in entry.fields}
        for entry in bibtexparser.parse_file(str(written)).entries
    }


def exported_types(tmp_path: Path, manager: ReferenceManager, name: str = "out.bib") -> dict:
    """The written file as ``{key: entry type}``."""
    written = manager.export_to(tmp_path / name)
    return {entry.key: entry.entry_type for entry in bibtexparser.parse_file(str(written)).entries}


def test_biblatex_only_types_keep_their_biblatex_name(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library")
    manager.add({"title": "A Page"}, type="webpage", key="web2020")
    manager.add({"title": "A Tool"}, type="software", key="tool2021")
    manager.add({"title": "A Report"}, type="report", key="report2022")
    manager.add({"title": "A Thesis"}, type="thesis", key="thesis2023")

    assert exported_types(tmp_path, manager) == {
        "web2020": "online",
        "tool2021": "software",
        "report2022": "report",
        "thesis2023": "thesis",
    }


def test_the_exporter_writes_biblatex_field_spellings(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library")
    manager.add(
        {
            "title": "A Paper",
            "container-title": "Journal of Widgets",
            "publisher-place": "Berlin",
            "issued": {"date-parts": [[2020, 5]]},
            "accessed": {"date-parts": [[2021, 6, 15]]},
            "page": "10-20",
            "issue": "3",
            "DOI": "10.1234/widgets",
            "URL": "https://example.com/widgets",
            "version": "1.2",
        },
        type="article-journal",
        key="paper2020",
    )

    fields = exported_fields(tmp_path, manager)["paper2020"]
    assert fields["journaltitle"] == "Journal of Widgets"
    assert fields["location"] == "Berlin"
    assert fields["date"] == "2020-05"
    assert fields["urldate"] == "2021-06-15"
    assert fields["pages"] == "10-20"
    assert fields["number"] == "3"
    assert fields["doi"] == "10.1234/widgets"
    assert fields["url"] == "https://example.com/widgets"
    assert fields["version"] == "1.2"
    for bibtex_only in ("journal", "address", "year", "page"):
        assert bibtex_only not in fields, f"{bibtex_only} is a BibTeX spelling"


def test_a_partial_date_keeps_the_precision_it_has(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library")
    manager.add(
        {"title": "Year Only", "issued": {"date-parts": [[2020]]}},
        type="book",
        key="year2020",
    )
    manager.add(
        {"title": "A Month", "issued": {"date-parts": [[2021, 6]]}},
        type="book",
        key="month2021",
    )
    manager.add(
        {"title": "A Day", "issued": {"date-parts": [[2021, 6, 15]]}},
        type="book",
        key="full2021",
    )

    fields = exported_fields(tmp_path, manager)
    assert fields["year2020"]["date"] == "2020"
    assert fields["month2021"]["date"] == "2021-06"
    assert fields["full2021"]["date"] == "2021-06-15"


def test_a_biblatex_entry_survives_export_then_import(tmp_path: Path) -> None:
    first = ReferenceManager(tmp_path / "first")
    first.import_from(
        write(
            tmp_path,
            """@online{web2020,
  author    = {Doe, Jane},
  title     = {A Web Page},
  date      = {2020-05-01},
  urldate   = {2021-06-15},
  url       = {https://example.com/page},
  version   = {1.2},
  number    = {3},
  pages     = {1--10},
  location  = {Berlin},
  publisher = {Widget Press},
  note      = {A note},
  keywords  = {widgets, web}
}
""",
        )
    )
    original = first.find("web2020")[0]

    exported = first.export_to(tmp_path / "out.bib")
    second = ReferenceManager(tmp_path / "second")
    second.import_from(exported)
    imported = second.find("web2020")[0]

    assert imported.type == original.type == "webpage"
    assert imported.title == original.title
    assert imported.authors() == original.authors() == ["Doe"]
    assert imported.citation_key == original.citation_key
    assert imported.fields["issued"] == original.fields["issued"] == {"date-parts": [[2020, 5, 1]]}
    assert (
        imported.fields["accessed"]
        == original.fields["accessed"]
        == {"date-parts": [[2021, 6, 15]]}
    )
    assert imported.fields["URL"] == original.fields["URL"]
    assert imported.fields["version"] == original.fields["version"] == "1.2"
    assert imported.fields["issue"] == original.fields["issue"] == "3"
    assert imported.fields["page"] == original.fields["page"] == "1--10"
    assert imported.fields["publisher-place"] == original.fields["publisher-place"] == "Berlin"
    assert imported.fields["publisher"] == original.fields["publisher"] == "Widget Press"
    assert imported.fields["note"] == original.fields["note"] == "A note"
    assert imported.fields["keyword"] == original.fields["keyword"] == "widgets, web"


def test_a_journal_container_survives_export_then_import(tmp_path: Path) -> None:
    first = ReferenceManager(tmp_path / "first")
    first.import_from(
        write(
            tmp_path,
            """@article{paper2020,
  title        = {On Widgets},
  journaltitle = {Journal of Widgets},
  date         = {2020}
}
""",
        )
    )

    exported = first.export_to(tmp_path / "out.bib")
    second = ReferenceManager(tmp_path / "second")
    second.import_from(exported)
    imported = second.find("paper2020")[0]

    assert imported.type == "article-journal"
    assert imported.fields["container-title"] == "Journal of Widgets"
    assert imported.fields["issued"] == {"date-parts": [[2020]]}


def test_a_collection_never_reaches_the_export(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library")
    manager.add(
        {"title": "On Widgets"},
        type="article-journal",
        key="smith2020",
        collections=["Konferenzen/2024"],
    )

    written = manager.export_to(tmp_path / "out.bib")

    text = written.read_text(encoding="utf-8")
    assert "collections" not in text
    assert "Konferenzen" not in text
