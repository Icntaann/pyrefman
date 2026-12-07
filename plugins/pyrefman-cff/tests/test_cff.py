"""CFF import: the shapes CFF files really have, and what becomes of them.

The samples are lifted from JabRef's CFF importer resources and from the ``CITATION.cff``
of a real project, so the tests read the shapes tools write rather than the ones the
schema would allow.
"""

from __future__ import annotations

from pathlib import Path

from cff_support import MULTILINE, PREFERRED, REAL, VALID, manager_at, write
from pyrefman_cff import entries_from_text


def test_the_text_function_reads_a_document_without_a_file() -> None:
    entries, warnings = entries_from_text(VALID)

    assert warnings == []
    assert len(entries) == 1
    assert entries[0].type == "software"
    assert entries[0].fields["title"] == "Test"
    assert entries[0].fields["DOI"] == "10.0000/TEST"
    assert entries[0].fields["issued"] == {"date-parts": [[2000, 7, 2]]}


def test_the_text_function_reports_without_a_file_name() -> None:
    entries, warnings = entries_from_text('cff-version: "1.2.0"\nmessage: A message\n')

    assert entries == []
    assert warnings == ["no title, no entry — CFF cannot describe a work without one"], (
        "the caller knows the file it read, so the text function names none"
    )


def test_a_cff_file_imports_one_software_record_with_its_mapped_fields(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "CITATION.cff", VALID))

    assert len(report.added) == 1, report.warnings
    reference = manager.find("Test")[0]
    assert reference.type == "software"
    assert reference.fields["title"] == "Test"
    assert reference.fields["author"] == [
        {"family": "Smith", "given": "Joe", "non-dropping-particle": "van"},
        {"family": "Jones", "given": "Bob", "suffix": "Jr."},
    ]
    assert reference.fields["DOI"] == "10.0000/TEST"
    assert reference.fields["URL"] == "www.google.com"
    assert reference.fields["repository"] == "www.github.com"
    assert reference.fields["issued"] == {"date-parts": [[2000, 7, 2]]}
    assert reference.fields["abstract"] == "Test abstract."
    assert reference.fields["license"] == "MIT"
    assert reference.fields["version"] == "1.0"
    assert reference.fields["note"] == "Test entry.", "the CFF message is the record's note"
    assert reference.refman_extra["cff-version"] == "1.1.0"


def test_a_cffinit_file_carries_folded_text_orcids_keywords_and_its_version(
    tmp_path: Path,
) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "CITATION.cff", REAL))

    assert len(report.added) == 1, report.warnings
    reference = manager.find("JabRef")[0]
    assert reference.type == "software"
    assert reference.fields["abstract"] == (
        "JabRef is an open-source, cross-platform citation and reference management tool."
    ), "a folded scalar loses its line breaks, not its words"
    assert reference.fields["note"] == (
        "If you use this software, please cite it using the metadata from this file."
    )
    assert reference.fields["keyword"] == "reference manager, bibtex, biblatex"
    assert reference.fields["repository"] == "https://github.com/jabref/jabref/"
    assert reference.fields["URL"] == "https://www.jabref.org"
    assert reference.refman_extra["cff-version"] == "1.2.0", (
        "cff-version appears unquoted; it is still the text 1.2.0"
    )
    assert reference.fields["author"][0] == {
        "given": "Oliver",
        "family": "Kopp",
        "ORCID": "https://orcid.org/0000-0001-6962-4290",
    }


def test_a_literal_abstract_keeps_its_line_breaks(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "CITATION.cff", MULTILINE))

    abstract = manager.find("Multiline")[0].fields["abstract"]
    assert abstract.startswith("Lorem ipsum dolor sit amet")
    assert abstract.count("\n") == 4
    assert abstract.endswith("pulvinar.\n"), "a literal block keeps its trailing newline"


def test_a_preferred_citation_is_the_entry_and_the_report_names_the_choice(
    tmp_path: Path,
) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "CITATION.cff", PREFERRED))

    assert len(report.added) == 1, report.warnings
    assert any("preferred-citation used" in warning for warning in report.warnings)
    reference = manager.find("JabRef: BibTeX")[0]
    assert reference.type == "article"
    assert reference.fields["DOI"] == "10.47397/tb/44-3/tb138kopp-jabref"
    assert reference.fields["issued"] == {"date-parts": [[2023]]}
    assert reference.fields["author"][0]["ORCID"] == "https://orcid.org/0000-0001-6962-4290"
    assert reference.refman_extra["cff-version"] == "1.2.0", (
        "the document's version belongs to the block it carries"
    )
    assert manager.find("The software") == [], "the top-level entry is not imported beside it"


def test_an_empty_preferred_citation_falls_back_to_the_top_level_entry(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = (
        'cff-version: "1.2.0"\n'
        "title: Top-level work\n"
        "authors:\n"
        "  - family-names: Smith\n"
        "    given-names: Jane\n"
        "preferred-citation: {}\n"
    )

    report = manager.import_from(write(tmp_path / "CITATION.cff", body))

    assert len(report.added) == 1, report.warnings
    assert manager.find("Top-level work")[0].fields["title"] == "Top-level work"
    assert any(
        "preferred-citation" in warning and "empty" in warning for warning in report.warnings
    ), report.warnings


def test_a_key_outside_the_mapped_set_is_reported_and_not_dropped_silently(
    tmp_path: Path,
) -> None:
    manager = manager_at(tmp_path / "library")
    body = VALID.replace('message: "Test entry."\n', 'message: "Test entry."\ncommit: 10ad\n')

    report = manager.import_from(write(tmp_path / "CITATION.cff", body))

    assert len(report.added) == 1, report.warnings
    assert any("commit" in warning and "unknown" in warning for warning in report.warnings)
    assert "commit" not in manager.find("Test")[0].fields


def test_an_entry_without_a_title_is_a_report_not_an_empty_record(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = 'cff-version: "1.2.0"\nmessage: A message\nversion: "1.0"\n'

    report = manager.import_from(write(tmp_path / "CITATION.cff", body))

    assert report.added == []
    assert report.skipped == [str(tmp_path / "CITATION.cff")]
    assert any("no title" in warning for warning in report.warnings)


def test_a_file_that_is_not_a_cff_document_is_reported_not_raised(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "CITATION.cff", "aosdoioifjosdfikbasjc\n"))

    assert report.added == []
    assert report.skipped == [str(tmp_path / "CITATION.cff")]
    assert any("not a CFF document" in warning for warning in report.warnings)


def test_a_utf16_file_imports(tmp_path: Path) -> None:
    path = tmp_path / "CITATION.cff"
    path.write_bytes(VALID.encode("utf-16"))
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(path)

    assert len(report.added) == 1, report.warnings
    assert manager.find("Test")[0].fields["DOI"] == "10.0000/TEST"


def test_a_windows_1252_file_imports(tmp_path: Path) -> None:
    path = tmp_path / "CITATION.cff"
    path.write_bytes(VALID.replace("Smith", "Müller").encode("cp1252"))
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(path)

    assert len(report.added) == 1, report.warnings
    assert manager.find("Test")[0].fields["author"][0]["family"] == "Müller"


def test_fmt_selects_the_importer_by_name(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    path = write(tmp_path / "citation.txt", VALID)

    report = manager.import_from(path, fmt="cff")

    assert len(report.added) == 1, report.warnings
