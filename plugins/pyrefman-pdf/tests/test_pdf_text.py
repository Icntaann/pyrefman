"""Text identifiers: read only when metadata has none, and only when they name one work."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from pdf_support import StubResolver, arxiv_kind, doi_kind, isbn_kind, make_pdf
from pyrefman_pdf import REFERENCES_HEADINGS, SCHEME_SLOTS, PdfImporter

from pyrefman import ReferenceManager
from pyrefman.core.resolution import IdentifierKind
from pyrefman.plugins import Registry


def manager_for(
    tmp_path: Path, kinds: list | None = None, resolvers: list | None = None
) -> ReferenceManager:
    registry = Registry()
    registry.register("importers", PdfImporter())
    for kind in kinds or []:
        registry.register("identifiers", kind)
    for resolver in resolvers or []:
        registry.register("resolvers", resolver)
    return ReferenceManager(tmp_path / "library", registry=registry)


def test_a_doi_in_the_first_pages_text_becomes_the_records_doi(tmp_path: Path) -> None:
    manager = manager_for(tmp_path, kinds=[doi_kind()])
    pdf = make_pdf(
        tmp_path,
        docinfo={"/Title": "On Widgets"},
        text=[["On Widgets", "Jane Smith", "doi:10.1234/widgets"]],
    )

    manager.import_from(pdf, enrich=False)

    reference = manager.find("widgets")[0]
    assert reference.title == "On Widgets"
    assert reference.fields["DOI"] == "10.1234/widgets"
    assert reference.provenance["DOI"]["source"] == "pdf-text"


def test_a_metadata_identifier_keeps_the_text_from_being_read(tmp_path: Path) -> None:
    manager = manager_for(tmp_path, kinds=[doi_kind()])
    pdf = make_pdf(
        tmp_path,
        docinfo={"/Title": "On Widgets", "/Subject": "doi:10.1111/meta"},
        text=[["doi:10.9999/from-the-text"]],
    )

    manager.import_from(pdf, enrich=False)

    reference = manager.find("widgets")[0]
    assert reference.fields["DOI"] == "10.1111/meta"
    assert reference.provenance["DOI"]["source"] == "pdf-docinfo"


def test_the_scan_uses_the_registry_the_manager_hands_the_importer(tmp_path: Path) -> None:
    """A kind only this registry owns recognises the value; the installed ones do not."""
    widget = IdentifierKind(
        scheme="doi",
        patterns=(re.compile(r"doi:widget-[a-z]+"),),
        validate=lambda candidate: candidate.split(":", 1)[1],
    )
    manager = manager_for(tmp_path, kinds=[widget])
    pdf = make_pdf(
        tmp_path,
        docinfo={"/Title": "On Widgets"},
        text=[["doi:widget-alpha"]],
    )

    manager.import_from(pdf, enrich=False)

    assert manager.find("widgets")[0].fields["DOI"] == "widget-alpha"


def test_the_scan_finds_only_what_the_facade_can_resolve(tmp_path: Path) -> None:
    """A scheme without a kind is unknown to the scan and to ``add`` alike."""
    resolver = StubResolver("doi", "doi")
    manager = manager_for(tmp_path, resolvers=[resolver])
    pdf = make_pdf(
        tmp_path,
        docinfo={"/Title": "On Widgets"},
        text=[["On Widgets", "doi:10.1234/widgets"]],
    )

    report = manager.import_from(pdf, enrich=False)

    assert "DOI" not in manager.find("widgets")[0].fields
    assert any("no identifier" in warning for warning in report.warnings)
    assert manager.add(identifier="10.1234/widgets") is None
    assert resolver.seen == [], "the resolver is never asked about a scheme nobody owns"
    assert manager.last_resolution is not None
    assert "unknown identifier" in (manager.last_resolution.error or "")


def test_page_one_alone_decides_when_it_names_an_identifier(tmp_path: Path) -> None:
    manager = manager_for(tmp_path, kinds=[doi_kind()])
    pdf = make_pdf(
        tmp_path,
        docinfo={"/Title": "On Widgets"},
        text=[["doi:10.1234/widgets"], ["doi:10.9999/a-citation"]],
    )

    report = manager.import_from(pdf, enrich=False)

    reference = manager.find("widgets")[0]
    assert reference.fields["DOI"] == "10.1234/widgets"
    assert not any("different doi" in warning for warning in report.warnings)


def test_page_two_is_read_when_page_one_names_nothing(tmp_path: Path) -> None:
    manager = manager_for(tmp_path, kinds=[arxiv_kind()])
    pdf = make_pdf(
        tmp_path,
        docinfo={"/Title": "On Widgets"},
        text=[["On Widgets"], ["arXiv:2101.00001v2"]],
    )

    manager.import_from(pdf, enrich=False)

    reference = manager.find("widgets")[0]
    assert reference.refman_extra["identifiers"]["arxiv"] == "2101.00001"


def test_page_three_is_read_and_page_four_is_not(tmp_path: Path) -> None:
    manager = manager_for(tmp_path, kinds=[doi_kind()])
    pdf = make_pdf(
        tmp_path,
        docinfo={"/Title": "On Widgets"},
        text=[["On Widgets"], ["page two"], ["page three"], ["doi:10.1234/late"]],
    )

    report = manager.import_from(pdf, enrich=False)

    reference = manager.find("widgets")[0]
    assert "DOI" not in reference.fields
    assert "DOI" not in reference.provenance
    assert any("no identifier in the text" in warning for warning in report.warnings)


def test_a_references_heading_hides_what_is_under_it(tmp_path: Path) -> None:
    manager = manager_for(tmp_path, kinds=[doi_kind()])
    pdf = make_pdf(
        tmp_path,
        docinfo={"/Title": "On Widgets"},
        text=[["On Widgets"], ["References", "[1] Someone else, doi:10.9999/cited"]],
    )

    report = manager.import_from(pdf, enrich=False)

    reference = manager.find("widgets")[0]
    assert "DOI" not in reference.fields
    assert any("no identifier in the text" in warning for warning in report.warnings)


def test_text_above_the_references_heading_still_counts(tmp_path: Path) -> None:
    manager = manager_for(tmp_path, kinds=[doi_kind()])
    pdf = make_pdf(
        tmp_path,
        docinfo={"/Title": "On Widgets"},
        text=[
            ["On Widgets"],
            ["doi:10.1234/widgets", "References", "doi:10.9999/cited"],
        ],
    )

    manager.import_from(pdf, enrich=False)

    reference = manager.find("widgets")[0]
    assert reference.fields["DOI"] == "10.1234/widgets"


def test_a_numbered_german_heading_also_hides_the_citations(tmp_path: Path) -> None:
    manager = manager_for(tmp_path, kinds=[doi_kind()])
    pdf = make_pdf(
        tmp_path,
        docinfo={"/Title": "On Widgets"},
        text=[["On Widgets"], ["7 Literaturverzeichnis:", "doi:10.9999/cited"]],
    )

    manager.import_from(pdf, enrich=False)

    assert "DOI" not in manager.find("widgets")[0].fields


def test_a_references_heading_ends_the_scan_for_later_pages(tmp_path: Path) -> None:
    manager = manager_for(tmp_path, kinds=[doi_kind()])
    pdf = make_pdf(
        tmp_path,
        docinfo={"/Title": "On Widgets"},
        text=[["On Widgets"], ["References"], ["doi:10.9999/cited"]],
    )

    manager.import_from(pdf, enrich=False)

    assert "DOI" not in manager.find("widgets")[0].fields


def test_identical_hits_are_one_hit(tmp_path: Path) -> None:
    manager = manager_for(tmp_path, kinds=[doi_kind()])
    pdf = make_pdf(
        tmp_path,
        docinfo={"/Title": "On Widgets"},
        text=[["doi:10.1234/widgets", "footer doi:10.1234/widgets"]],
    )

    report = manager.import_from(pdf, enrich=False)

    reference = manager.find("widgets")[0]
    assert reference.fields["DOI"] == "10.1234/widgets"
    assert not any("different doi" in warning for warning in report.warnings)


def test_identical_hits_on_different_pages_are_one_hit(tmp_path: Path) -> None:
    manager = manager_for(tmp_path, kinds=[doi_kind()])
    pdf = make_pdf(
        tmp_path,
        docinfo={"/Title": "On Widgets"},
        text=[["On Widgets"], ["doi:10.1234/widgets"], ["footer doi:10.1234/widgets"]],
    )

    report = manager.import_from(pdf, enrich=False)

    reference = manager.find("widgets")[0]
    assert reference.fields["DOI"] == "10.1234/widgets"
    assert not any("different doi" in warning for warning in report.warnings)


def test_two_values_of_one_scheme_adopt_neither_and_name_both(tmp_path: Path) -> None:
    manager = manager_for(tmp_path, kinds=[doi_kind(), arxiv_kind()])
    pdf = make_pdf(
        tmp_path,
        docinfo={"/Title": "On Widgets"},
        text=[["doi:10.1234/one", "doi:10.5678/two", "arXiv:2101.00001"]],
    )

    report = manager.import_from(pdf, enrich=False)

    reference = manager.find("widgets")[0]
    assert "DOI" not in reference.fields
    assert reference.refman_extra["identifiers"]["arxiv"] == "2101.00001"
    conflict = [warning for warning in report.warnings if "different doi" in warning]
    assert len(conflict) == 1
    assert "10.1234/one" in conflict[0] and "10.5678/two" in conflict[0]


def test_two_values_across_pages_adopt_neither(tmp_path: Path) -> None:
    manager = manager_for(tmp_path, kinds=[doi_kind()])
    pdf = make_pdf(
        tmp_path,
        docinfo={"/Title": "On Widgets"},
        text=[["On Widgets"], ["doi:10.1234/one"], ["doi:10.5678/two"]],
    )

    report = manager.import_from(pdf, enrich=False)

    assert "DOI" not in manager.find("widgets")[0].fields
    conflict = [warning for warning in report.warnings if "different doi" in warning]
    assert len(conflict) == 1
    assert "10.1234/one" in conflict[0] and "10.5678/two" in conflict[0]


def test_an_isbn_in_the_text_lands_in_the_isbn_field(tmp_path: Path) -> None:
    manager = manager_for(tmp_path, kinds=[isbn_kind()])
    pdf = make_pdf(
        tmp_path,
        docinfo={"/Title": "On Widgets"},
        text=[["ISBN 978-3-16-148410-0"]],
    )

    manager.import_from(pdf, enrich=False)

    reference = manager.find("widgets")[0]
    assert reference.fields["ISBN"] == "9783161484100"
    assert reference.provenance["ISBN"]["source"] == "pdf-text"


def test_a_year_and_a_page_range_are_not_read_as_an_isbn(tmp_path: Path) -> None:
    manager = manager_for(tmp_path, kinds=[isbn_kind()])
    pdf = make_pdf(
        tmp_path,
        docinfo={"/Title": "On Widgets"},
        text=[["Published 2020", "pages 100-120"]],
    )

    manager.import_from(pdf, enrich=False)

    assert "ISBN" not in manager.find("widgets")[0].fields


@pytest.mark.parametrize("heading", sorted(REFERENCES_HEADINGS))
def test_every_references_heading_hides_what_is_under_it(tmp_path: Path, heading: str) -> None:
    manager = manager_for(tmp_path, kinds=[doi_kind()])
    pdf = make_pdf(
        tmp_path,
        docinfo={"/Title": "On Widgets"},
        text=[["On Widgets"], [heading, "doi:10.9999/cited"]],
    )

    manager.import_from(pdf, enrich=False)

    assert "DOI" not in manager.find("widgets")[0].fields


EXAMPLES = {
    "arxiv": ("arXiv:2101.00001", arxiv_kind, "2101.00001"),
    "doi": ("doi:10.1234/widgets", doi_kind, "10.1234/widgets"),
    "isbn": ("ISBN 978-3-16-148410-0", isbn_kind, "9783161484100"),
}


@pytest.mark.parametrize("scheme", sorted(SCHEME_SLOTS))
def test_every_adopted_scheme_lands_in_its_slot(tmp_path: Path, scheme: str) -> None:
    spelling, kind, value = EXAMPLES[scheme]
    manager = manager_for(tmp_path, kinds=[kind()])
    pdf = make_pdf(
        tmp_path,
        docinfo={"/Title": "On Widgets", "/Subject": spelling},
    )

    manager.import_from(pdf, enrich=False)

    reference = manager.find("widgets")[0]
    slot = SCHEME_SLOTS[scheme]
    if slot.startswith("custom."):
        assert reference.refman_extra["identifiers"][slot.rpartition(".")[2]] == value
    else:
        assert reference.fields[slot] == value


def test_a_pdf_is_enriched_by_default(tmp_path: Path) -> None:
    resolver = StubResolver("doi", "doi", fields={"DOI": "10.1234/widgets", "page": "1-10"})
    manager = manager_for(tmp_path, kinds=[doi_kind()], resolvers=[resolver])
    pdf = make_pdf(
        tmp_path,
        docinfo={"/Title": "On Widgets", "/Subject": "doi:10.1234/widgets"},
    )

    manager.import_from(pdf)

    reference = manager.find("widgets")[0]
    assert resolver.seen == ["10.1234/widgets"]
    assert reference.fields["page"] == "1-10"


def test_enrichment_resolves_every_identifier_the_text_supplied(tmp_path: Path) -> None:
    doi = StubResolver("doi", "doi", fields={"DOI": "10.1234/widgets", "page": "1-10"})
    arxiv = StubResolver(
        "arxiv",
        "arxiv",
        fields={
            "title": "A Study of Widgets",
            "custom": {"identifiers": {"arXiv": "2101.00001"}},
        },
    )
    isbn = StubResolver(
        "isbn",
        "isbn",
        fields={"ISBN": "9783161484100", "publisher": "Widget Press"},
    )
    manager = manager_for(
        tmp_path,
        kinds=[doi_kind(), arxiv_kind(), isbn_kind()],
        resolvers=[doi, arxiv, isbn],
    )
    pdf = make_pdf(
        tmp_path,
        docinfo={"/Title": "On Widgets"},
        text=[["doi:10.1234/widgets arXiv:2101.00001 ISBN 978-3-16-148410-0"]],
    )

    manager.import_from(pdf)

    assert doi.seen == ["10.1234/widgets"]
    assert arxiv.seen == ["2101.00001"]
    assert isbn.seen == ["9783161484100"]
    references = manager.find("widgets")
    assert len(references) == 1
    reference = references[0]
    assert reference.fields["page"] == "1-10"
    assert reference.fields["publisher"] == "Widget Press"
    assert reference.refman_extra["identifiers"]["arxiv"] == "2101.00001"
