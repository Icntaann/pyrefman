"""Hayagriva import: a real Typst bibliography, its parent blocks and its encodings.

The files here are lifted from Hayagriva's own test data and from a Papis export, so the
shapes are the ones tools really write rather than the ones the format could allow.
"""

from __future__ import annotations

import re
from pathlib import Path

from pyrefman_hayagriva import HayagrivaImporter

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry

REAL = """\
# Taken from the Hayagriva test suite.
zygos:
    type: Article
    author:
        - Prekas, George
        - Kogias, Marios
        - Bugnion, Edouard
    title:
        value: "ZygOS: Achieving Low Tail Latency for Microsecond-Scale Networked Tasks"
        verbatim: true
    date: 2017
    page-range: 325-341
    serial-number:
        doi: 10.1145/3132747.3132780
    parent:
        - type: Proceedings
          title: Proceedings of the 26th Symposium on Operating Systems Principles
          publisher: Association for Computing Machinery
          location: New York, NY, USA
          serial-number: { isbn: "978-1450350853" }

donne:
    type: Book
    title: The "Anniversaries" and the "Epicedes and Obsequies"
    author: Donne, John
    editor: ["Stringer, Gary A.", "Pebworth, Ted-Larry"]
    location: Bloomington
    volume: 6
    publisher: Indiana University Press
    date: 1995
"""

CSL_YAML = """\
---
references:
- id: test
  type: article
  author:
  - literal: "Test Author"
  title: "Test Title"
  issued: 2020-10-14
  url: http://example.com
"""


def manager_at(root: Path) -> ReferenceManager:
    registry = Registry()
    registry.register("importers", HayagrivaImporter())
    return ReferenceManager(root, registry=registry)


def write(path: Path, body: str) -> Path:
    path.write_text(body, encoding="utf-8")
    return path


def test_a_real_hayagriva_file_imports(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.yaml", REAL))

    assert len(report.added) == 2, report.warnings
    zygos = manager.find("ZygOS")[0]
    assert zygos.citation_key == "zygos"
    assert zygos.type == "article"
    assert zygos.fields["author"] == [
        {"family": "Prekas", "given": "George"},
        {"family": "Kogias", "given": "Marios"},
        {"family": "Bugnion", "given": "Edouard"},
    ]
    assert zygos.fields["issued"] == {"date-parts": [[2017]]}
    assert zygos.fields["page"] == "325-341"
    assert zygos.fields["DOI"] == "10.1145/3132747.3132780"
    assert zygos.fields["container-title"] == (
        "Proceedings of the 26th Symposium on Operating Systems Principles"
    )
    assert zygos.fields["publisher"] == "Association for Computing Machinery"


def test_the_real_fixture_maps_a_string_author_and_a_name_list(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "in.yaml", REAL))

    donne = manager.find("Anniversaries")[0]
    assert donne.type == "book"
    assert donne.fields["author"] == [{"family": "Donne", "given": "John"}]
    assert donne.fields["editor"] == [
        {"family": "Stringer", "given": "Gary A."},
        {"family": "Pebworth", "given": "Ted-Larry"},
    ]
    assert donne.fields["publisher-place"] == "Bloomington"
    assert donne.fields["volume"] == "6"
    assert donne.fields["publisher"] == "Indiana University Press"
    assert donne.fields["issued"] == {"date-parts": [[1995]]}


def test_each_required_hayagriva_type_maps_onto_a_csl_type(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = """\
article-entry:
    type: Article
    title: An article
book-entry:
    type: Book
    title: A book
chapter-entry:
    type: Chapter
    title: A chapter
web-entry:
    type: Web
    title: A page
report-entry:
    type: Report
    title: A report
thesis-entry:
    type: Thesis
    title: A thesis
software-entry:
    type: Software
    title: A program
"""

    report = manager.import_from(write(tmp_path / "in.yaml", body))

    assert report.warnings == []
    assert [(record.citation_key, record.type) for record in manager.find("")] == [
        ("article-entry", "article"),
        ("book-entry", "book"),
        ("chapter-entry", "chapter"),
        ("web-entry", "webpage"),
        ("report-entry", "report"),
        ("thesis-entry", "thesis"),
        ("software-entry", "software"),
    ]


def test_an_unknown_type_is_reported_and_imported_as_article(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = "weird:\n    type: Hologram\n    title: A hologram\n"

    report = manager.import_from(write(tmp_path / "in.yaml", body))

    assert len(report.added) == 1, "the entry still imports"
    assert manager.find("A hologram")[0].type == "article"
    assert any("unknown type 'Hologram'" in warning for warning in report.warnings)


def test_a_parent_block_yields_the_venue_and_the_publisher(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = """\
entry:
    type: Chapter
    title: The chapter
    publisher: The book's publisher
    parent:
        type: Book
        title: The Container Book
        publisher: The parent publisher
"""

    report = manager.import_from(write(tmp_path / "in.yaml", body))

    assert report.warnings == []
    reference = manager.find("The chapter")[0]
    assert reference.fields["container-title"] == "The Container Book"
    assert reference.fields["publisher"] == "The book's publisher", (
        "the entry's own publisher wins over the container's"
    )


def test_a_list_of_parents_takes_the_first_values(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = """\
entry:
    type: Article
    title: The article
    parent:
        - type: Proceedings
          title: The Proceedings
          publisher: The Society
        - type: Video
          title: A recording
"""

    manager.import_from(write(tmp_path / "in.yaml", body))

    reference = manager.find("The article")[0]
    assert reference.fields["container-title"] == "The Proceedings"
    assert reference.fields["publisher"] == "The Society"


def test_names_in_the_given_name_form_and_a_double_hyphen_page_range(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = """\
author:
- given-name: A. M.
  name: Turing
page-range: 230--265
parent:
  date: 1937
  issue: '1'
  title: Proceedings of the London Mathematical Society
  type: Periodical
  volume: s2-42
title: On Computable Numbers
type: Article
url: https://example.com/on-computable-numbers
"""

    report = manager.import_from(write(tmp_path / "in.yaml", body))

    assert report.warnings == [], "an unwrapped single entry is a Hayagriva document"
    reference = manager.find("On Computable Numbers")[0]
    assert reference.fields["author"] == [{"family": "Turing", "given": "A. M."}]
    assert reference.fields["page"] == "230-265", "Hayagriva's double hyphen becomes one"
    assert reference.fields["URL"] == "https://example.com/on-computable-numbers"
    assert reference.fields["container-title"] == ("Proceedings of the London Mathematical Society")


def test_a_url_and_a_title_may_be_formatted_text_mappings(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = """\
entry:
    type: Web
    title:
        value: The readable title
        short: Short
    url:
        value: https://example.com/page
        date: 2020-11-04
"""

    manager.import_from(write(tmp_path / "in.yaml", body))

    reference = manager.find("The readable title")[0]
    assert reference.fields["title"] == "The readable title"
    assert reference.fields["URL"] == "https://example.com/page"


def test_a_date_may_be_a_year_an_iso_string_or_a_yaml_date(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = """\
year-entry:
    type: Article
    title: Year only
    date: 2017
month-entry:
    type: Article
    title: Month and day
    date: 2020-06-26
approx-entry:
    type: Article
    title: Approximate
    date: ~2003-06-21
"""

    manager.import_from(write(tmp_path / "in.yaml", body))

    assert manager.find("Year only")[0].fields["issued"] == {"date-parts": [[2017]]}
    assert manager.find("Month and day")[0].fields["issued"] == {"date-parts": [[2020, 6, 26]]}
    assert manager.find("Approximate")[0].fields["issued"] == {"date-parts": [[2003, 6, 21]]}, (
        "Hayagriva's ~ marks an approximate date; its parts are still readable"
    )


def test_serial_number_identifiers_and_a_bare_number(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = """\
identifiers:
    type: Article
    title: With identifiers
    serial-number:
        doi: 10.1145/3132747.3132780
        isbn: 978-1450350853
        issn: 2412-3129
bare:
    type: Report
    title: With a bare number
    serial-number: RFC 2845
"""

    manager.import_from(write(tmp_path / "in.yaml", body))

    identifiers = manager.find("With identifiers")[0]
    assert identifiers.fields["DOI"] == "10.1145/3132747.3132780"
    assert identifiers.fields["ISBN"] == "978-1450350853"
    assert identifiers.fields["ISSN"] == "2412-3129"
    assert manager.find("With a bare number")[0].fields["number"] == "RFC 2845"


def test_an_unknown_field_is_named_and_not_taken(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    body = """\
entry:
    type: Video
    title: A video
    affiliated:
        - role: director
          names: Cameron, James
"""

    report = manager.import_from(write(tmp_path / "in.yaml", body))

    reference = manager.find("A video")[0]
    assert "affiliated" not in reference.fields
    assert any(
        "unknown field(s)" in warning and "affiliated" in warning for warning in report.warnings
    )


def test_the_signature_matches_a_real_entry_and_not_a_csl_yaml_export() -> None:
    importer = HayagrivaImporter()

    (signature,) = importer.signatures
    assert signature.kind == "regex"
    assert re.search(signature.value, REAL) is not None, "the real fixture is recognised"
    assert re.search(signature.value, CSL_YAML) is None, (
        "a CSL YAML export must not match the Hayagriva signature"
    )
    assert re.search(signature.value, "  type: article\n") is None, (
        "the key has to be at column zero, as JabRef's CSL YAML's indented type: is not"
    )
    assert importer.priority == -1, "lower than CSL YAML's 0, so a contested file never ties"


def test_a_csl_yaml_file_is_named_and_yields_no_records_with_this_plugin_alone(
    tmp_path: Path,
) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.yaml", CSL_YAML))

    assert report.added == [] and report.skipped
    assert any("looks like CSL YAML" in warning for warning in report.warnings)
    assert not any("neither" in warning for warning in report.warnings), (
        "the file is a CSL YAML file, not an undecidable one"
    )


def test_a_file_that_is_neither_dialect_is_reported_not_raised(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.yaml", "title: just a mapping\n"))

    assert report.added == [] and report.skipped
    assert any("Hayagriva" in warning and "CSL YAML" in warning for warning in report.warnings)


def test_a_utf16_file_imports(tmp_path: Path) -> None:
    path = tmp_path / "in.yaml"
    path.write_bytes(REAL.encode("utf-16"))
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(path)

    assert len(report.added) == 2, report.warnings
    assert manager.find("ZygOS")[0].citation_key == "zygos"


def test_a_windows_1252_file_imports(tmp_path: Path) -> None:
    path = tmp_path / "in.yaml"
    path.write_bytes(REAL.replace("ZygOS", "Über ZygOS").encode("cp1252"))
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(path)

    assert len(report.added) == 2, report.warnings
    assert manager.find("Über ZygOS")[0].fields["title"].startswith("Über ZygOS")


def test_fmt_selects_the_importer_by_name(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    path = write(tmp_path / "bibliography.txt", REAL)

    report = manager.import_from(path, fmt="hayagriva")

    assert len(report.added) == 2, report.warnings
    assert manager.find("ZygOS")[0].citation_key == "zygos"


def test_the_sniff_defers_a_csl_root_and_claims_anything_else() -> None:
    importer = HayagrivaImporter()

    assert importer.sniff("references:\n- id: test\n") is False
    assert importer.sniff("# a comment\nreferences:\n- id: test\n") is False, (
        "the CSL YAML importer's own sniff covers a commented root"
    )
    assert importer.sniff("# a comment\n---\nreferences:\n- id: test\n") is True, (
        "a root the CSL sniff misses is claimed here so it is reported, not raised over"
    )
    assert importer.sniff("") is False
    assert importer.sniff("zygos:\n    type: Article\n") is True
    assert importer.sniff("plain prose that is not either dialect\n") is True, (
        "so load() reports it instead of selection raising"
    )
