"""Writing a library as a TEI P5 document.

TEI is the encoding the Text Encoding Initiative defines for scholarly editions, and a
``biblStruct`` is its bibliographic record. The exporter writes one document with a
``teiHeader`` and one ``biblStruct`` per reference: an analytic title and its authors, the
journal or book as a monographic container, and an imprint carrying the date and pages.
Export only — TEI describes a digital edition, so this package reads nothing back.
"""

from __future__ import annotations

from pathlib import Path
from xml.etree import ElementTree

from pyrefman.core.model import Reference

__all__ = ["TeiExporter"]

#: The TEI namespace every document this package writes is bound to.
TEI_NAMESPACE = "http://www.tei-c.org/ns/1.0"

#: CSL types that describe a part of a larger work: their own title and authors sit in
#: ``analytic`` and the work they belong to in ``monogr``.
ANALYTIC_TYPES = frozenset(
    {
        "article",
        "article-journal",
        "article-magazine",
        "article-newspaper",
        "chapter",
        "entry",
        "entry-dictionary",
        "entry-encyclopedia",
        "paper-conference",
        "post-weblog",
        "webpage",
    }
)

#: Analytic types whose container is a periodical, so its title is a journal title.
JOURNAL_TYPES = frozenset({"article-journal", "article-magazine", "article-newspaper"})


class TeiExporter:
    """Writes references as one TEI P5 document.

    Every reference becomes one ``biblStruct`` inside a single ``listBibl``, in the order
    the library lists them. An analytic type carries its title, authors and DOI in
    ``analytic`` and its container in ``monogr``; every other type carries them in
    ``monogr`` alone. The imprint holds the publisher, place, volume, issue, page and
    year, and a URL is a ``ptr`` beside the bibliographic description.

    Attributes
    ----------
    name : str
        ``"tei"``, the format name ``export_to`` asks for.
    extensions : tuple of str
        ``(".xml",)``.
    """

    name = "tei"
    extensions: tuple[str, ...] = (".xml",)

    def write(self, references: list[Reference], path: Path) -> Path:
        """Write references to one TEI ``.xml`` document.

        Parameters
        ----------
        references : list of Reference
            The records to write, in the order given.
        path : pathlib.Path
            The file to write. Overwritten if it exists; UTF-8.

        Returns
        -------
        pathlib.Path
            The file that was written, so a caller can chain or assert on it.
        """
        root = ElementTree.Element(_tei("TEI"))
        _header_element(root)
        text = ElementTree.SubElement(root, _tei("text"))
        body = ElementTree.SubElement(text, _tei("body"))
        list_bibl = ElementTree.SubElement(body, _tei("listBibl"))
        for reference in references:
            _bibl_struct(list_bibl, reference)
        ElementTree.indent(root, space="  ")
        ElementTree.register_namespace("", TEI_NAMESPACE)
        document = ElementTree.tostring(root, encoding="unicode")
        path.write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n' + document + "\n", encoding="utf-8"
        )
        return path


def _tei(name: str) -> str:
    """A child element name in the TEI namespace, so the root binds it as default."""
    return f"{{{TEI_NAMESPACE}}}{name}"


def _header_element(root: ElementTree.Element) -> None:
    """Write the mandatory ``teiHeader`` describing an export of a private library."""
    header = ElementTree.SubElement(root, _tei("teiHeader"))
    file_desc = ElementTree.SubElement(header, _tei("fileDesc"))
    title_stmt = ElementTree.SubElement(file_desc, _tei("titleStmt"))
    ElementTree.SubElement(title_stmt, _tei("title")).text = "pyrefman library export"
    publication = ElementTree.SubElement(file_desc, _tei("publicationStmt"))
    ElementTree.SubElement(publication, _tei("p")).text = "unpublished"
    source = ElementTree.SubElement(file_desc, _tei("sourceDesc"))
    ElementTree.SubElement(source, _tei("p")).text = "Generated from a pyrefman library"


def _bibl_struct(parent: ElementTree.Element, reference: Reference) -> None:
    """Append one ``biblStruct`` for a reference."""
    bibl = ElementTree.SubElement(parent, _tei("biblStruct"), {"type": reference.type})
    analytic = reference.type in ANALYTIC_TYPES
    if analytic:
        section = ElementTree.SubElement(bibl, _tei("analytic"))
        _title_element(section, reference.title, "a")
        _name_elements(section, reference.fields.get("author"), "author")
        _identifier_element(section, reference)
    monogr = ElementTree.SubElement(bibl, _tei("monogr"))
    if analytic:
        _container_element(monogr, reference)
        _name_elements(monogr, reference.fields.get("editor"), "editor")
    else:
        _title_element(monogr, reference.title, "m")
        _name_elements(monogr, reference.fields.get("author"), "author")
        _name_elements(monogr, reference.fields.get("editor"), "editor")
        _identifier_element(monogr, reference)
    _imprint_element(monogr, reference)
    _url_element(bibl, reference)


def _title_element(parent: ElementTree.Element, text: str, level: str) -> None:
    """Write a non-empty title as a ``title`` at the given TEI level."""
    if not text:
        return
    ElementTree.SubElement(parent, _tei("title"), {"level": level}).text = text


def _container_element(monogr: ElementTree.Element, reference: Reference) -> None:
    """Write the journal or book an analytic item sits in as a monographic title."""
    container = _field_text(reference, "container-title")
    level = "j" if reference.type in JOURNAL_TYPES else "m"
    _title_element(monogr, container, level)


def _name_elements(parent: ElementTree.Element, value: object, tag: str) -> None:
    """Write a CSL name list as ``author`` or ``editor`` elements.

    A personal name keeps its forename and surname. A name with only a literal, such as
    an organisation, is written as TEI's unparsed ``name``.
    """
    if not isinstance(value, list):
        return
    for name in value:
        if not isinstance(name, dict):
            continue
        family = str(name.get("family") or "").strip()
        given = str(name.get("given") or "").strip()
        literal = str(name.get("literal") or "").strip()
        if not (family or given or literal):
            continue
        element = ElementTree.SubElement(parent, _tei(tag))
        if family or given:
            person = ElementTree.SubElement(element, _tei("persName"))
            if given:
                ElementTree.SubElement(person, _tei("forename")).text = given
            if family:
                ElementTree.SubElement(person, _tei("surname")).text = family
        else:
            ElementTree.SubElement(element, _tei("name")).text = literal


def _identifier_element(parent: ElementTree.Element, reference: Reference) -> None:
    """Write the DOI as an ``idno`` beside the work it identifies."""
    doi = _field_text(reference, "DOI")
    if doi:
        ElementTree.SubElement(parent, _tei("idno"), {"type": "DOI"}).text = doi


def _url_element(parent: ElementTree.Element, reference: Reference) -> None:
    """Write the URL as a ``ptr`` pointing at the online copy."""
    url = _field_text(reference, "URL")
    if url:
        ElementTree.SubElement(parent, _tei("ptr"), {"target": url})


def _imprint_element(monogr: ElementTree.Element, reference: Reference) -> None:
    """Write place, volume, issue, page, publisher and year as the ``imprint``."""
    imprint = ElementTree.SubElement(monogr, _tei("imprint"))
    place = _field_text(reference, "publisher-place")
    if place:
        ElementTree.SubElement(imprint, _tei("pubPlace")).text = place
    for unit, field in (("volume", "volume"), ("issue", "issue"), ("page", "page")):
        value = _field_text(reference, field)
        if value:
            ElementTree.SubElement(imprint, _tei("biblScope"), {"unit": unit}).text = value
    publisher = _field_text(reference, "publisher")
    if publisher:
        ElementTree.SubElement(imprint, _tei("publisher")).text = publisher
    if reference.year:
        ElementTree.SubElement(imprint, _tei("date")).text = reference.year


def _field_text(reference: Reference, name: str) -> str:
    """A scalar field as stripped text, empty when the record does not carry one."""
    value = reference.fields.get(name)
    if value is None or isinstance(value, bool):
        return ""
    if isinstance(value, str | int | float):
        return str(value).strip()
    return ""
