"""CFF export: one document per record, and what comes back when it is read again."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from cff_support import VALID, manager_at, write

SOFTWARE = {
    "title": "Widget",
    "author": [
        {
            "family": "Smith",
            "given": "Jane",
            "non-dropping-particle": "van",
            "suffix": "Jr.",
            "ORCID": "https://orcid.org/0000-0001-6962-4290",
            "affiliation": "Widget Labs",
        },
        {"literal": "The Widget Consortium"},
    ],
    "issued": {"date-parts": [[2020, 5, 1]]},
    "DOI": "10.1234/widget",
    "URL": "https://example.com/widget",
    "repository": "https://github.com/example/widget",
    "abstract": "A tool for widgets.\nIt is small.",
    "keyword": "widgets, tools",
    "license": "MIT",
    "version": "2.1",
    "note": "Please cite the paper.",
}


def test_one_reference_is_one_file_holding_one_entry(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add(SOFTWARE, type="software", key="widget")

    written = manager.export_to(tmp_path / "CITATION.cff", fmt="cff")

    assert written == tmp_path / "CITATION.cff"
    document = yaml.safe_load(written.read_text(encoding="utf-8"))
    assert isinstance(document, dict), "a CFF file is a mapping, not a list of entries"
    assert "references" not in document
    assert document["cff-version"] == "1.2.0"
    assert document["message"] == "Please cite the paper."
    assert document["title"] == "Widget"
    assert document["type"] == "software"
    assert document["authors"] == [
        {
            "family-names": "Smith",
            "given-names": "Jane",
            "name-particle": "van",
            "name-suffix": "Jr.",
            "orcid": "https://orcid.org/0000-0001-6962-4290",
            "affiliation": "Widget Labs",
        },
        {"name": "The Widget Consortium"},
    ]
    assert str(document["date-released"]) == "2020-05-01"
    assert document["identifiers"] == [{"type": "doi", "value": "10.1234/widget"}]
    assert document["url"] == "https://example.com/widget"
    assert document["repository-code"] == "https://github.com/example/widget"
    assert document["abstract"] == "A tool for widgets.\nIt is small."
    assert document["keywords"] == ["widgets", "tools"]
    assert document["license"] == "MIT"
    assert document["version"] == "2.1"


@pytest.mark.parametrize("date_parts", [[2020], [2020, 5]])
def test_a_date_without_a_day_is_left_out_rather_than_invented(
    tmp_path: Path, date_parts: list[int]
) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add(
        {"title": "Partial date", "issued": {"date-parts": [date_parts]}},
        type="software",
        key="partial",
    )

    written = manager.export_to(tmp_path / "CITATION.cff", fmt="cff")

    document = yaml.safe_load(written.read_text(encoding="utf-8"))
    assert "date-released" not in document, (
        "CFF wants YYYY-MM-DD; a year or a month would need an invented day"
    )


def test_a_book_is_written_as_a_software_file_whose_preferred_citation_is_the_book(
    tmp_path: Path,
) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add(
        {
            "title": "Widgets in Practice",
            "author": [{"family": "Smith", "given": "Jane"}],
            "issued": {"date-parts": [[2020, 5, 1]]},
            "DOI": "10.1234/book",
        },
        type="book",
        key="book",
    )

    written = manager.export_to(tmp_path / "CITATION.cff", fmt="cff")

    document = yaml.safe_load(written.read_text(encoding="utf-8"))
    assert document["type"] == "software", "CFF 1.2 allows only software or dataset at the root"
    assert document["title"] == "Widgets in Practice"
    assert document["authors"] == [{"family-names": "Smith", "given-names": "Jane"}]
    citation = document["preferred-citation"]
    assert citation["type"] == "book"
    assert citation["title"] == "Widgets in Practice"
    assert citation["authors"] == [{"family-names": "Smith", "given-names": "Jane"}]
    assert citation["date-released"] == "2020-05-01"
    assert citation["identifiers"] == [{"type": "doi", "value": "10.1234/book"}]


def test_a_book_imports_back_as_a_book_from_its_software_envelope(tmp_path: Path) -> None:
    first = manager_at(tmp_path / "first")
    first.add(
        {
            "title": "Widgets in Practice",
            "author": [{"family": "Smith", "given": "Jane"}],
            "DOI": "10.1234/book",
        },
        type="book",
        key="book",
    )
    written = first.export_to(tmp_path / "CITATION.cff", fmt="cff")

    second = manager_at(tmp_path / "second")
    report = second.import_from(written)

    assert len(report.added) == 1, report.warnings
    imported = second.find("Widgets in Practice")[0]
    assert imported.type == "book"
    assert imported.fields["DOI"] == "10.1234/book"


def test_a_license_that_is_not_a_single_spdx_identifier_is_left_out(
    tmp_path: Path,
) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add(
        {"title": "Widget", "license": "All rights reserved"}, type="software", key="widget"
    )

    written = manager.export_to(tmp_path / "CITATION.cff", fmt="cff")

    document = yaml.safe_load(written.read_text(encoding="utf-8"))
    assert "license" not in document, "CFF 1.2 accepts only an SPDX identifier here"


@pytest.mark.parametrize("license_text", ["MIT OR Apache-2.0", "mit"])
def test_a_license_expression_or_wrong_case_is_not_written_as_an_spdx_identifier(
    tmp_path: Path, license_text: str
) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "Widget", "license": license_text}, type="software", key="widget")

    written = manager.export_to(tmp_path / "CITATION.cff", fmt="cff")

    document = yaml.safe_load(written.read_text(encoding="utf-8"))
    assert "license" not in document


def test_a_dataset_keeps_the_dataset_root_type(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add(
        {"title": "Widget measurements", "author": [{"literal": "Widget Lab"}]},
        type="dataset",
        key="measurements",
    )

    written = manager.export_to(tmp_path / "CITATION.cff", fmt="cff")

    document = yaml.safe_load(written.read_text(encoding="utf-8"))
    assert document["type"] == "dataset"
    assert "preferred-citation" not in document


def test_an_exported_file_imports_back_to_the_same_record(tmp_path: Path) -> None:
    first = manager_at(tmp_path / "first")
    first.import_from(write(tmp_path / "source.cff", VALID))
    written = first.export_to(tmp_path / "CITATION.cff", fmt="cff")

    second = manager_at(tmp_path / "second")
    report = second.import_from(written)

    assert len(report.added) == 1, report.warnings
    imported = second.find("Test")[0]
    assert imported.type == "software"
    assert imported.fields["title"] == "Test"
    assert imported.fields["author"] == [
        {"family": "Smith", "given": "Joe", "non-dropping-particle": "van"},
        {"family": "Jones", "given": "Bob", "suffix": "Jr."},
    ]
    assert imported.fields["DOI"] == "10.0000/TEST"
    assert imported.fields["URL"] == "www.google.com"
    assert imported.fields["repository"] == "www.github.com"
    assert imported.fields["issued"] == {"date-parts": [[2000, 7, 2]]}
    assert imported.fields["abstract"] == "Test abstract."
    assert imported.fields["license"] == "MIT"
    assert imported.fields["version"] == "1.0"
    assert imported.refman_extra["cff-version"] == "1.2.0", (
        "the schema pins cff-version, so what is written always says 1.2.0"
    )


def test_an_older_cff_version_leaves_as_the_one_the_schema_accepts(tmp_path: Path) -> None:
    first = manager_at(tmp_path / "first")
    first.import_from(write(tmp_path / "source.cff", VALID))

    written = first.export_to(tmp_path / "CITATION.cff", fmt="cff")

    document = yaml.safe_load(written.read_text(encoding="utf-8"))
    assert document["cff-version"] == "1.2.0"
    assert first.find("Test")[0].refman_extra["cff-version"] == "1.1.0", (
        "the library keeps the version the record arrived in"
    )


def test_every_mapped_field_survives_the_round_trip(tmp_path: Path) -> None:
    first = manager_at(tmp_path / "first")
    first.add(SOFTWARE, type="software", key="widget")
    written = first.export_to(tmp_path / "CITATION.cff", fmt="cff")

    second = manager_at(tmp_path / "second")
    second.import_from(written)

    imported = second.find("Widget")[0]
    assert imported.type == "software"
    assert imported.fields["title"] == "Widget"
    assert imported.fields["author"] == SOFTWARE["author"], (
        "particles, suffixes, ORCIDs and affiliations stay with their author"
    )
    assert imported.fields["DOI"] == "10.1234/widget"
    assert imported.fields["URL"] == "https://example.com/widget"
    assert imported.fields["repository"] == "https://github.com/example/widget"
    assert imported.fields["issued"] == {"date-parts": [[2020, 5, 1]]}
    assert imported.fields["abstract"] == "A tool for widgets.\nIt is small."
    assert imported.fields["keyword"] == "widgets, tools"
    assert imported.fields["license"] == "MIT"
    assert imported.fields["version"] == "2.1"
    assert imported.fields["note"] == "Please cite the paper."


def test_each_further_reference_goes_to_a_sibling_file(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "First"}, type="software", key="first")
    manager.add({"title": "Second"}, type="dataset", key="second")
    manager.add({"title": "Third"}, type="report", key="third")

    written = manager.export_to(tmp_path / "out.cff", fmt="cff")

    assert written == tmp_path / "out.cff"
    assert yaml.safe_load(written.read_text(encoding="utf-8"))["title"] == "First"
    sibling = tmp_path / "out-second.cff"
    assert yaml.safe_load(sibling.read_text(encoding="utf-8"))["title"] == "Second"
    assert yaml.safe_load((tmp_path / "out-third.cff").read_text())["title"] == "Third"
    assert len(list(tmp_path.glob("*.cff"))) == 3


def test_an_empty_library_still_leaves_the_requested_path(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    written = manager.export_to(tmp_path / "CITATION.cff", fmt="cff")

    assert written == tmp_path / "CITATION.cff"
    assert written.read_text(encoding="utf-8") == ""
