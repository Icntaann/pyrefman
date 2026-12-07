"""Writing EndNote XML that the package's own reader reads back.

The file keeps the shape the importer knows: ``<xml><records>`` with one ``<record>`` per
reference, and only the elements that :mod:`pyrefman_endnote.xml` maps. The round trip is
the proof of the mapping: an export is read again without a report line.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from pyrefman.core.model import Reference

#: CSL item types onto the EndNote ``ref-type`` name and number the importer reads back.
#: The name is what the package's importer trusts; EndNote itself records the number, so a
#: file opened there shows the same type. A number is left out where EndNote's code means
#: something else: its ``13`` is "Document", not the generic article written here. A type
#: with no name in this table falls back to ``Generic``.
_REF_TYPES = {
    "article": ("Generic", ""),
    "article-journal": ("Journal Article", "17"),
    "article-magazine": ("Magazine Article", "19"),
    "article-newspaper": ("Newspaper Article", "23"),
    "book": ("Book", "6"),
    "chapter": ("Book Section", "5"),
    "dataset": ("Dataset", ""),
    "graphic": ("Artwork", "2"),
    "manuscript": ("Manuscript", "24"),
    "map": ("Map", "20"),
    "paper-conference": ("Conference Paper", "10"),
    "patent": ("Patent", "25"),
    "report": ("Report", "27"),
    "thesis": ("Thesis", "32"),
    "webpage": ("Web Page", "12"),
}

#: What a type without an EndNote counterpart becomes: a generic record, read back as
#: ``article``, without a report line.
_FALLBACK_REF_TYPE = ("Generic", "")


class EndnoteExporter:
    """Writes references as an EndNote XML library that can be read back.

    Attributes
    ----------
    name : str
        ``"endnote"``, the format name ``export_to`` asks for.
    extensions : tuple of str
        ``(".xml",)``, the suffix EndNote exports use.
    """

    name = "endnote"
    extensions: tuple[str, ...] = (".xml",)

    def write(self, references: list[Reference], path: Path) -> Path:
        """Write references to an EndNote XML file.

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
        root = ET.Element("xml")
        records = ET.SubElement(root, "records")
        for reference in references:
            records.append(_record(reference))
        ET.indent(root)
        path.write_bytes(ET.tostring(root, encoding="utf-8", xml_declaration=True))
        return path


def _record(reference: Reference) -> ET.Element:
    """One reference as a ``<record>`` with the elements the importer maps."""
    record = ET.Element("record")
    name, number = _REF_TYPES.get(reference.type, _FALLBACK_REF_TYPE)
    ref_type = ET.SubElement(record, "ref-type", {"name": name})
    if number:
        ref_type.text = number
    _contributors(record, reference)
    _titles(record, reference)
    _text(record, "pages", _field(reference, "page"))
    _text(record, "volume", _field(reference, "volume"))
    _text(record, "number", _field(reference, "issue"))
    _dates(record, reference)
    _text(record, "publisher", _field(reference, "publisher"))
    _text(record, "pub-location", _field(reference, "publisher-place"))
    _text(record, "abstract", _field(reference, "abstract"))
    _urls(record, reference)
    _keywords(record, reference)
    _text(record, "isbn", _field(reference, "ISBN"))
    _text(record, "electronic-resource-num", _field(reference, "DOI"))
    _label(record, reference)
    return record


def _contributors(record: ET.Element, reference: Reference) -> None:
    """Authors and editors, in the two contributor groups the importer reads."""
    groups = [
        ("authors", _names(reference, "author")),
        ("secondary-authors", _names(reference, "editor")),
    ]
    populated = [(tag, names) for tag, names in groups if names]
    if not populated:
        return
    contributors = ET.SubElement(record, "contributors")
    for tag, names in populated:
        group = ET.SubElement(contributors, tag)
        for name in names:
            ET.SubElement(group, "author").text = name


def _names(reference: Reference, role: str) -> list[str]:
    """One contributor role as the ``Family, Given`` lines the importer reads."""
    names = reference.fields.get(role)
    if not isinstance(names, list):
        return []
    return [text for text in (_name_text(name) for name in names) if text]


def _name_text(name: object) -> str:
    """One CSL name as text.

    A family name keeps its comma even without a given name, so it does not read back as
    a literal; a literal is written bare, the one shape the importer takes for one.
    """
    if not isinstance(name, dict):
        return ""
    family = str(name.get("family") or "").strip()
    given = str(name.get("given") or "").strip()
    if family:
        return f"{family}, {given}" if given else f"{family},"
    return str(name.get("literal") or "").strip()


def _titles(record: ET.Element, reference: Reference) -> None:
    """The work's title and, when it has one, the container it sits in.

    An empty title is left out rather than written as an empty element: the reader
    treats a record without a title as one it cannot file, so writing ``<title/>`` would
    turn a lossy record into a report line on every re-import.
    """
    title = reference.title
    container = _field(reference, "container-title")
    if not title.strip() and not container:
        return
    titles = ET.SubElement(record, "titles")
    if title.strip():
        ET.SubElement(titles, "title").text = title
    if container:
        ET.SubElement(titles, "secondary-title").text = container


def _dates(record: ET.Element, reference: Reference) -> None:
    """The issued year, omitted entirely when the record has none."""
    year = reference.year
    if not year:
        return
    dates = ET.SubElement(record, "dates")
    ET.SubElement(dates, "year").text = year


def _urls(record: ET.Element, reference: Reference) -> None:
    """The work's URL in the related-links group EndNote uses for it."""
    url = _field(reference, "URL")
    if not url:
        return
    urls = ET.SubElement(record, "urls")
    related = ET.SubElement(urls, "related-urls")
    ET.SubElement(related, "url").text = url


def _keywords(record: ET.Element, reference: Reference) -> None:
    """One ``<keyword>`` per keyword, split where the importer joined them."""
    value = reference.fields.get("keyword")
    if isinstance(value, str):
        keywords = [part for part in value.split(", ") if part]
    elif isinstance(value, list):
        keywords = [part.strip() for part in value if isinstance(part, str) and part.strip()]
    else:
        return
    if not keywords:
        return
    element = ET.SubElement(record, "keywords")
    for keyword in keywords:
        ET.SubElement(element, "keyword").text = keyword


def _label(record: ET.Element, reference: Reference) -> None:
    """The citation key in EndNote's label slot, which the importer reads back."""
    if reference.citation_key:
        ET.SubElement(record, "label").text = reference.citation_key


def _text(parent: ET.Element, tag: str, value: str) -> None:
    """Add an element carrying ``value``, unless the field is empty."""
    if value:
        ET.SubElement(parent, tag).text = value


def _field(reference: Reference, name: str) -> str:
    """A scalar field as text, empty when the value is absent or not a scalar.

    A list or a mapping in a scalar slot would otherwise be written as its Python repr
    (``['1', '2']``), which no reader can use. Those values are left out instead; the
    fields that are repeatable in CSL — names and keywords — have their own writer.
    """
    value = reference.fields.get(name)
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value)
    return ""
