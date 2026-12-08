"""TEI export: one document, one biblStruct per reference, the fields a reader expects."""

from __future__ import annotations

from pathlib import Path
from xml.etree import ElementTree

from pyrefman_tei import TeiExporter
from tei_support import manager_at

NS = "http://www.tei-c.org/ns/1.0"


def _tag(name: str) -> str:
    """A fully qualified TEI element name, so the assertions pin the namespace too."""
    return f"{{{NS}}}{name}"


def _first(element: ElementTree.Element, *path: str) -> ElementTree.Element:
    """The first element at a TEI path below ``element``, failing loudly when absent."""
    found = element
    for name in path:
        child = next((item for item in found if item.tag == _tag(name)), None)
        assert child is not None, f"{element.tag} has no {name}"
        found = child
    return found


def _text_at(element: ElementTree.Element, *path: str) -> str:
    """The text of the element at a TEI path, whitespace collapsed."""
    return " ".join("".join(_first(element, *path).itertext()).split())


def _bibl_structs(written: Path) -> list[ElementTree.Element]:
    """Every ``biblStruct`` in an exported document, in document order."""
    root = ElementTree.parse(written).getroot()
    return list(root.iter(_tag("biblStruct")))


def _scope(imprint: ElementTree.Element, unit: str) -> str:
    """The text of the ``biblScope`` with one unit in an imprint."""
    scopes = [
        element
        for element in imprint
        if element.tag == _tag("biblScope") and element.get("unit") == unit
    ]
    assert len(scopes) == 1, f"expected one biblScope unit={unit!r}, got {len(scopes)}"
    return "".join(scopes[0].itertext())


def test_an_export_writes_one_document_with_a_header_and_one_bibl_struct_per_reference(
    tmp_path: Path,
) -> None:
    library = manager_at(tmp_path / "library")
    library.add({"title": "First Work"}, type="book", key="first")
    library.add({"title": "Second Work"}, type="book", key="second")

    written = library.export_to(tmp_path / "library.xml", fmt="tei")

    assert written == tmp_path / "library.xml", "the requested path is the file written"
    root = ElementTree.parse(written).getroot()
    assert root.tag == _tag("TEI"), "the document root is TEI in the TEI namespace"
    assert len(root.findall(_tag("teiHeader"))) == 1, "exactly one teiHeader"
    assert len(_bibl_structs(written)) == 2, "one biblStruct per reference"


def test_an_article_carries_title_authors_container_year_pages_doi_and_url(
    tmp_path: Path,
) -> None:
    library = manager_at(tmp_path / "library")
    library.add(
        {
            "title": "Benthic response to ice-edge-induced particle flux",
            "author": [
                {"family": "Schewe", "given": "Ingo"},
                {"literal": "Alfred Wegener Institute"},
            ],
            "container-title": "Polar Biology",
            "volume": "26",
            "issue": "9",
            "page": "610-620",
            "issued": {"date-parts": [[2003]]},
            "DOI": "10.1007/s00300-003-0526-8",
            "URL": "https://doi.org/10.1007/s00300-003-0526-8",
        },
        type="article-journal",
        key="schewe2003",
    )

    written = library.export_to(tmp_path / "library.xml", fmt="tei")
    bibl = _bibl_structs(written)[0]

    analytic = _first(bibl, "analytic")
    assert _text_at(analytic, "title") == "Benthic response to ice-edge-induced particle flux"
    assert _first(analytic, "title").get("level") == "a", "the item title is analytic"

    authors = [element for element in analytic if element.tag == _tag("author")]
    assert len(authors) == 2
    assert _text_at(authors[0], "persName", "forename") == "Ingo"
    assert _text_at(authors[0], "persName", "surname") == "Schewe"
    assert _text_at(authors[1], "name") == "Alfred Wegener Institute", "a literal name"

    monogr = _first(bibl, "monogr")
    assert _text_at(monogr, "title") == "Polar Biology", "the container is monographic"
    assert _first(monogr, "title").get("level") == "j"

    imprint = _first(monogr, "imprint")
    assert _text_at(imprint, "date") == "2003"
    assert _scope(imprint, "volume") == "26"
    assert _scope(imprint, "issue") == "9"
    assert _scope(imprint, "page") == "610-620"

    idno = _first(analytic, "idno")
    assert idno.get("type") == "DOI"
    assert (idno.text or "").strip() == "10.1007/s00300-003-0526-8"

    ptr = _first(bibl, "ptr")
    assert ptr.get("target") == "https://doi.org/10.1007/s00300-003-0526-8"


def test_a_book_carries_its_title_authors_publisher_and_year_in_the_monograph(
    tmp_path: Path,
) -> None:
    library = manager_at(tmp_path / "library")
    library.add(
        {
            "title": "A new microcosm",
            "author": [{"family": "Mock", "given": "T"}],
            "publisher": "Springer",
            "publisher-place": "Heidelberg",
            "issued": {"date-parts": [[2019, 5, 17]]},
        },
        type="book",
        key="mock2019",
    )

    written = library.export_to(tmp_path / "library.xml", fmt="tei")
    bibl = _bibl_structs(written)[0]

    assert [element for element in bibl if element.tag == _tag("analytic")] == []
    monogr = _first(bibl, "monogr")
    assert _text_at(monogr, "title") == "A new microcosm"
    assert _first(monogr, "title").get("level") == "m"
    assert _text_at(monogr, "author", "persName", "forename") == "T"
    assert _text_at(monogr, "author", "persName", "surname") == "Mock"
    imprint = _first(monogr, "imprint")
    assert _text_at(imprint, "publisher") == "Springer"
    assert _text_at(imprint, "pubPlace") == "Heidelberg"
    assert _text_at(imprint, "date") == "2019", "an exact date still exports as its year"


def test_a_reference_without_authors_or_a_year_still_exports_valid_xml(tmp_path: Path) -> None:
    library = manager_at(tmp_path / "library")
    library.add(
        {"title": "An orphan work", "container-title": "Polar Biology"},
        type="article-journal",
        key="orphan",
    )

    written = library.export_to(tmp_path / "library.xml", fmt="tei")

    root = ElementTree.parse(written).getroot()
    assert root.tag == _tag("TEI"), "the document is still well-formed TEI"
    bibl = _bibl_structs(written)[0]
    analytic = _first(bibl, "analytic")
    assert _text_at(analytic, "title") == "An orphan work"
    assert [element for element in analytic if element.tag == _tag("author")] == []
    monogr = _first(bibl, "monogr")
    assert _text_at(monogr, "title") == "Polar Biology", "the container still exports"
    imprint = _first(monogr, "imprint")
    assert [element for element in imprint if element.tag == _tag("date")] == []


def test_the_exporter_answers_to_tei_and_writes_xml() -> None:
    exporter = TeiExporter()

    assert exporter.name == "tei"
    assert exporter.extensions == (".xml",)


def test_the_exporter_is_reachable_by_the_format_argument(tmp_path: Path) -> None:
    library = manager_at(tmp_path / "library")
    library.add({"title": "A work"}, type="book", key="work")

    assert "tei" in library.registry.of("exporters")
    written = library.export_to(tmp_path / "library.xml", fmt="tei")

    assert written.is_file(), "export_to picked the tei exporter by name"
    structures = _bibl_structs(written)
    assert len(structures) == 1
    assert _text_at(structures[0], "monogr", "title") == "A work"


def test_xml_special_characters_in_a_title_survive(tmp_path: Path) -> None:
    title = 'Über "Widgets": a #study of A & B <C>'
    library = manager_at(tmp_path / "library")
    library.add({"title": title}, type="book", key="odd")

    written = library.export_to(tmp_path / "library.xml", fmt="tei")

    assert _text_at(_bibl_structs(written)[0], "monogr", "title") == title
