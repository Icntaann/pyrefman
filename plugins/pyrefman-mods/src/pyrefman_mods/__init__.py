"""Reading and writing MODS, the shape repository exports and library catalogues write.

A MODS document is one ``mods`` element or a ``modsCollection`` holding one per record.
The importer maps a deliberately small subset onto CSL, counts everything else once per
file and names it in the import report, and never raises for the content. The exporter
writes that same subset back as one collection document, so its own output imports without
a report line.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from pyrefman.core.encoding import read_text
from pyrefman.core.importing import ImportedEntry
from pyrefman.core.model import Reference
from pyrefman.core.selection import Signature

__all__ = ["ModsExporter", "ModsImporter", "entries_from_text"]

#: The MODS namespace every document this package writes is bound to.
MODS_NAMESPACE = "http://www.loc.gov/mods/v3"


def _mods_tag(name: str) -> str:
    """A child element name in the MODS namespace, so the root can bind it as default."""
    return f"{{{MODS_NAMESPACE}}}{name}"


class ModsExporter:
    """Writes references as one MODS collection document.

    Every record becomes one ``mods`` element inside a single ``modsCollection``, in the
    order the library lists them. Only the elements the package's importer reads are
    written, so the file imports back without a report line about unsupported content.

    Attributes
    ----------
    name : str
        ``"mods"``, the format name ``export_to`` asks for.
    extensions : tuple of str
        ``(".xml",)``.
    """

    name = "mods"
    extensions: tuple[str, ...] = (".xml",)

    def write(self, references: list[Reference], path: Path) -> Path:
        """Write references to one ``.xml`` collection document.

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
        root = ElementTree.Element(_mods_tag("modsCollection"))
        for reference in references:
            _record_element(root, reference)
        ElementTree.indent(root, space="  ")
        ElementTree.register_namespace("", MODS_NAMESPACE)
        body = ElementTree.tostring(root, encoding="unicode")
        path.write_text('<?xml version="1.0" encoding="UTF-8"?>\n' + body + "\n", encoding="utf-8")
        return path


def _record_element(parent: ElementTree.Element, reference: Reference) -> ElementTree.Element:
    """Append one ``mods`` record for a reference and return it."""
    record = ElementTree.SubElement(parent, _mods_tag("mods"))
    _title_element(record, reference.title)
    _names_element(record, reference.fields.get("author"), "author")
    _names_element(record, reference.fields.get("editor"), "editor")
    _type_elements(record, reference.type)
    _origin_element(record, reference)
    _language_element(record, reference)
    _abstract_element(record, reference)
    _note_elements(record, reference)
    _host_element(record, reference)
    _identifier_elements(record, reference)
    _location_element(record, reference)
    return record


#: A CSL item type onto the MODS genre literal this package's importer reads back.
_TYPE_GENRES = {
    "article": "article",
    "article-journal": "journalArticle",
    "article-newspaper": "newspaper article",
    "paper-conference": "conference publication",
    "book": "book",
    "chapter": "chapter",
    "thesis": "thesis",
    "report": "report",
    "software": "software",
    "dataset": "dataset",
    "webpage": "webpage",
    "map": "map",
    "graphic": "photograph",
}

#: A CSL item type with no genre of its own onto the ``typeOfResource`` that names it.
_TYPE_RESOURCES = {
    "motion_picture": "moving image",
    "musical_score": "notated music",
}

#: A CSL type onto the genre of the host item it sits in.
_HOST_GENRES = {
    "article-journal": "periodical",
    "article-newspaper": "newspaper",
    "chapter": "book",
    "paper-conference": "proceedings",
}

#: A CSL page string split into its ends; a word processor may have used a dash.
_PAGE_RANGE = re.compile(r"^\s*(\S+?)\s*[-\u2013\u2014]\s*(\S+)\s*$")


def _field_text(reference: Reference, name: str) -> str:
    """A scalar field as stripped text, empty when the record does not carry one."""
    value = reference.fields.get(name)
    if value is None or isinstance(value, bool):
        return ""
    if isinstance(value, str | int | float):
        return str(value).strip()
    return ""


def _title_element(record: ElementTree.Element, title: str) -> None:
    """Write a record's title as the primary ``titleInfo``."""
    if not title:
        return
    title_info = ElementTree.SubElement(record, _mods_tag("titleInfo"))
    ElementTree.SubElement(title_info, _mods_tag("title")).text = title


def _names_element(record: ElementTree.Element, value: object, role: str) -> None:
    """Write a CSL name list as ``name`` elements carrying the importer's role word."""
    if not isinstance(value, list):
        return
    for name in value:
        if not isinstance(name, dict):
            continue
        family = str(name.get("family") or "").strip()
        given = str(name.get("given") or "").strip()
        literal = str(name.get("literal") or "").strip()
        if not family and not given and not literal:
            continue
        element = ElementTree.SubElement(record, _mods_tag("name"))
        if family:
            element.set("type", "personal")
            _name_part(element, "family", family)
            if given:
                _name_part(element, "given", given)
        else:
            element.set("type", "corporate" if literal else "personal")
            _name_part(element, "", literal or given)
        role_element = ElementTree.SubElement(element, _mods_tag("role"))
        term = ElementTree.SubElement(
            role_element, _mods_tag("roleTerm"), {"authority": "marcrelator", "type": "text"}
        )
        term.text = role


def _name_part(parent: ElementTree.Element, kind: str, text: str) -> None:
    """One ``namePart``; no type is the bare form the importer reads as a literal."""
    part = ElementTree.SubElement(parent, _mods_tag("namePart"))
    if kind:
        part.set("type", kind)
    part.text = text


def _type_elements(record: ElementTree.Element, item_type: str) -> None:
    """Write the genre, or the resource, that makes the importer return this type."""
    genre = _TYPE_GENRES.get(item_type)
    if genre:
        element = ElementTree.SubElement(record, _mods_tag("genre"), {"authority": "local"})
        element.text = genre
    resource = _TYPE_RESOURCES.get(item_type)
    if resource:
        ElementTree.SubElement(record, _mods_tag("typeOfResource")).text = resource


def _origin_element(record: ElementTree.Element, reference: Reference) -> None:
    """Write the issued date, publisher and place as ``originInfo``."""
    date = _date_text(reference)
    publisher = _field_text(reference, "publisher")
    place = _field_text(reference, "publisher-place")
    if not date and not publisher and not place:
        return
    origin = ElementTree.SubElement(record, _mods_tag("originInfo"))
    if date:
        ElementTree.SubElement(origin, _mods_tag("dateIssued"), {"keyDate": "yes"}).text = date
    if publisher:
        ElementTree.SubElement(origin, _mods_tag("publisher")).text = publisher
    if place:
        place_element = ElementTree.SubElement(origin, _mods_tag("place"))
        term = ElementTree.SubElement(place_element, _mods_tag("placeTerm"), {"type": "text"})
        term.text = place


def _date_text(reference: Reference) -> str:
    """``issued`` as ``YYYY``, ``YYYY-MM`` or ``YYYY-MM-DD``, the precision it has."""
    issued = reference.fields.get("issued")
    if not isinstance(issued, dict):
        return ""
    parts = issued.get("date-parts")
    if not isinstance(parts, list) or not parts or not isinstance(parts[0], list):
        return ""
    values = [
        part
        for part in parts[0][:3]
        if isinstance(part, int) and not isinstance(part, bool) and part
    ]
    if not values:
        return ""
    text = f"{values[0]:04d}"
    for value in values[1:]:
        text += f"-{value:02d}"
    return text


def _language_element(record: ElementTree.Element, reference: Reference) -> None:
    """Write the language as a text ``languageTerm``, the form the importer reads."""
    language = _field_text(reference, "language")
    if not language:
        return
    element = ElementTree.SubElement(record, _mods_tag("language"))
    ElementTree.SubElement(element, _mods_tag("languageTerm"), {"type": "text"}).text = language


def _abstract_element(record: ElementTree.Element, reference: Reference) -> None:
    """Write the abstract as one ``abstract`` element."""
    abstract = _field_text(reference, "abstract")
    if abstract:
        ElementTree.SubElement(record, _mods_tag("abstract")).text = abstract


def _note_elements(record: ElementTree.Element, reference: Reference) -> None:
    """Write each line of the note as its own ``note``, the shape the importer joins."""
    note = _field_text(reference, "note")
    for line in note.splitlines():
        if line.strip():
            ElementTree.SubElement(record, _mods_tag("note")).text = line


def _host_element(record: ElementTree.Element, reference: Reference) -> None:
    """Write the container, volume, issue and pages as ``relatedItem type=\"host\"``."""
    container = _field_text(reference, "container-title")
    volume = _field_text(reference, "volume")
    issue = _field_text(reference, "issue")
    page = _field_text(reference, "page")
    if not container and not volume and not issue and not page:
        return
    host = ElementTree.SubElement(record, _mods_tag("relatedItem"), {"type": "host"})
    if container:
        _title_element(host, container)
    genre = _HOST_GENRES.get(reference.type)
    if genre:
        ElementTree.SubElement(host, _mods_tag("genre"), {"authority": "marc"}).text = genre
    if volume or issue or page:
        part = ElementTree.SubElement(host, _mods_tag("part"))
        for kind, number in (("volume", volume), ("issue", issue)):
            if number:
                detail = ElementTree.SubElement(part, _mods_tag("detail"), {"type": kind})
                ElementTree.SubElement(detail, _mods_tag("number")).text = number
        if page:
            _page_element(part, page)


def _page_element(part: ElementTree.Element, page: str) -> None:
    """Write a page string as a page ``extent``, splitting a range at its dash."""
    extent = ElementTree.SubElement(part, _mods_tag("extent"), {"unit": "page"})
    match = _PAGE_RANGE.match(page)
    if match is None:
        ElementTree.SubElement(extent, _mods_tag("start")).text = page
        return
    ElementTree.SubElement(extent, _mods_tag("start")).text = match.group(1)
    ElementTree.SubElement(extent, _mods_tag("end")).text = match.group(2)


def _identifier_elements(record: ElementTree.Element, reference: Reference) -> None:
    """Write DOI, ISBN and ISSN as the identifier kinds the importer maps."""
    for csl_name, kind in (("DOI", "doi"), ("ISBN", "isbn"), ("ISSN", "issn")):
        value = _field_text(reference, csl_name)
        if value:
            ElementTree.SubElement(record, _mods_tag("identifier"), {"type": kind}).text = value


def _location_element(record: ElementTree.Element, reference: Reference) -> None:
    """Write the URL as the ``location/url`` the importer reads."""
    url = _field_text(reference, "URL")
    if not url:
        return
    location = ElementTree.SubElement(record, _mods_tag("location"))
    ElementTree.SubElement(location, _mods_tag("url")).text = url


class ModsImporter:
    """Reads a MODS file and hands the core CSL-shaped entries.

    Attributes
    ----------
    name : str
        ``"mods"``, recorded as the provenance source of every field it produces.
    extensions : tuple of str
        ``(".xml",)``.
    signatures : tuple of Signature
        The two roots MODS occurs with, ``mods`` and ``modsCollection``; the root element
        and not installation order decides which ``.xml`` importer reads a file.
    priority : int
        ``0``. No two of the declared roots overlap, so there is nothing to outrank.
    """

    name = "mods"
    extensions: tuple[str, ...] = (".xml",)
    signatures: tuple[Signature, ...] = (
        Signature(kind="xml-root", value="mods"),
        Signature(kind="xml-root", value="modsCollection"),
    )
    priority = 0

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        """Read one MODS file.

        Parameters
        ----------
        path : pathlib.Path
            The file to read. It is decoded by
            :func:`pyrefman.core.encoding.read_text`, so UTF-16 and Windows-1252 exports
            import the same way as UTF-8.

        Returns
        -------
        entries : list of ImportedEntry
            One per ``mods`` record that carries a title, in document order.
        warnings : list of str
            What was skipped, guessed or left out, with the file name. Elements outside
            the supported subset are counted once per file, not once per occurrence.
        """
        try:
            text = read_text(path)
        except OSError as error:
            return [], [f"{path.name}: unreadable file ({error})"]
        entries, warnings = entries_from_text(text)
        return entries, [f"{path.name}: {warning}" for warning in warnings]


def entries_from_text(text: str) -> tuple[list[ImportedEntry], list[str]]:
    """Parse MODS that is already text.

    Parameters
    ----------
    text : str
        The whole document, already decoded.

    Returns
    -------
    entries : list of ImportedEntry
        One per ``mods`` record that carries a title, in document order. ``key`` is
        empty: MODS has no mapped citation key, and the manager derives one.
    warnings : list of str
        What was skipped, guessed or left out, without a file name.
        :meth:`ModsImporter.load` prefixes each line with the name of the file it read.
    """
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError as error:
        return [], [f"not well-formed XML ({error})"]

    records = _records_in(root)
    if not records:
        return [], ["no mods element; nothing imported"]

    entries: list[ImportedEntry] = []
    warnings: list[str] = []
    unsupported: Counter[str] = Counter()
    for position, record in enumerate(records, start=1):
        entry, reason = _read_record(record, unsupported)
        if entry is None:
            warnings.append(f"mods {position}: {reason}")
            continue
        entries.append(entry)
    if unsupported:
        found = ", ".join(f"{name} ({count})" for name, count in sorted(unsupported.items()))
        warnings.append(f"element(s) outside the supported subset not imported: {found}")
    return entries, warnings


def _records_in(root: ElementTree.Element) -> list[ElementTree.Element]:
    """The ``mods`` elements a document holds: its own root, or each child of a collection."""
    if _local(root.tag) == "mods":
        return [root]
    if _local(root.tag) == "modsCollection":
        return [child for child in root if _local(child.tag) == "mods"]
    return []


def _local(tag: object) -> str:
    """An element's name without its namespace, so a prefix or a default namespace is none."""
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1]


def _text(element: ElementTree.Element) -> str:
    """All text under an element, whitespace-collapsed: MODS values may sit in children."""
    return " ".join("".join(element.itertext()).split())


#: MODS genre literals, lower-cased, onto the CSL item type each one means. A repository
#: writes ``journalArticle``, a catalogue ``Book`` or ``Conference Publication``; the
#: authority names who coined the word, so the literal decides.
_GENRE_TYPES = {
    "article": "article",
    "journalarticle": "article-journal",
    "journal article": "article-journal",
    "academic journal": "article-journal",
    "newspaper article": "article-newspaper",
    "conference publication": "paper-conference",
    "conference paper": "paper-conference",
    "conference": "paper-conference",
    "proceedings": "paper-conference",
    "book": "book",
    "book chapter": "chapter",
    "chapter": "chapter",
    "thesis": "thesis",
    "dissertation": "thesis",
    "report": "report",
    "preprint": "article",
    "software": "software",
    "dataset": "dataset",
    "webpage": "webpage",
    "website": "webpage",
    "map": "map",
    "photograph": "graphic",
}

#: ``typeOfResource`` values, lower-cased, onto the CSL type where the value is specific.
#: ``text`` is deliberately absent: it covers a book and a paper alike, and the genre or
#: the host item says which.
_RESOURCE_TYPES = {
    "software, multimedia": "software",
    "still image": "graphic",
    "moving image": "motion_picture",
    "cartographic": "map",
    "notated music": "musical_score",
}

#: A host item's genre, lower-cased, onto the CSL type a record inside it has.
_CONTAINER_TYPES = {
    "periodical": "article-journal",
    "journal": "article-journal",
    "academic journal": "article-journal",
    "newspaper": "article-newspaper",
    "book": "chapter",
    "proceedings": "paper-conference",
    "conference publication": "paper-conference",
}

#: marcrelator codes, lower-cased, onto the role word this importer compares against.
_ROLES = {
    "aut": "author",
    "cre": "author",
    "edt": "editor",
}

#: The roles a ``name`` may carry and still be mapped; everything else is reported.
#: ``creator`` is marcrelator's word for the primary author, which MODS exports use.
_MAPPED_ROLES = frozenset({"", "author", "creator", "editor"})

#: The identifier kinds this importer maps, onto their CSL fields.
_IDENTIFIERS = {"doi": "DOI", "isbn": "ISBN", "issn": "ISSN"}

_DATE = re.compile(r"^(?P<year>\d{4})(?:-(?P<month>\d{1,2})(?:-(?P<day>\d{1,2}))?)?")


def _read_record(
    record: ElementTree.Element, unsupported: Counter[str]
) -> tuple[ImportedEntry | None, str]:
    """One ``mods`` element as an entry, or the reason it cannot become one."""
    title = ""
    authors: list[dict[str, str]] = []
    editors: list[dict[str, str]] = []
    genres: list[str] = []
    resource = ""
    origin: dict[str, Any] = {}
    identifiers: dict[str, Any] = {}
    located: dict[str, Any] = {}
    abstracts: list[str] = []
    languages: list[str] = []
    note_lines: list[str] = []
    host: ElementTree.Element | None = None

    for child in record:
        name = _local(child.tag)
        if name == "titleInfo":
            found_title = _title_of(child, unsupported)
            title = title or found_title
        elif name == "name":
            person, role = _name_of(child, unsupported)
            if person is not None:
                (editors if role == "editor" else authors).append(person)
        elif name == "genre":
            genres.append(_text(child))
        elif name == "typeOfResource":
            resource = resource or _text(child)
        elif name == "originInfo":
            found_origin = _origin_of(child, unsupported)
            origin = origin or found_origin
        elif name == "identifier":
            _identifier_into(identifiers, child, unsupported)
        elif name == "location":
            _location_into(located, child, unsupported)
        elif name == "abstract":
            abstracts.append(_text(child))
        elif name == "language":
            languages.append(_language_of(child, unsupported))
        elif name == "note":
            note_lines.append(_text(child))
        elif name == "relatedItem" and (child.get("type") or "").lower() == "host":
            host = host if host is not None else child
        elif name == "relatedItem":
            kind = (child.get("type") or "").strip().lower()
            unsupported[f"relatedItem (type={kind})" if kind else "relatedItem"] += 1
        else:
            unsupported[name] += 1

    host_fields: dict[str, Any] = {}
    host_genre = ""
    if host is not None:
        host_fields, host_genre = _host_of(host, unsupported)

    fields: dict[str, Any] = dict(origin)
    fields.update(identifiers)
    fields.update(located)
    if abstract := next((text for text in abstracts if text), ""):
        fields["abstract"] = abstract
    if language := next((text for text in languages if text), ""):
        fields["language"] = language
    if notes_present := [text for text in note_lines if text]:
        fields["note"] = "\n".join(notes_present)
    for key, value in host_fields.items():
        fields.setdefault(key, value)
    if title:
        fields["title"] = title
    if authors:
        fields["author"] = authors
    if editors:
        fields["editor"] = editors

    if not fields and not genres and not resource:
        return None, "empty record; skipped"
    if not title:
        return None, "no title; skipped"
    return ImportedEntry(key="", type=_type_of(genres, resource, host_genre), fields=fields), ""


def _host_of(element: ElementTree.Element, unsupported: Counter[str]) -> tuple[dict[str, Any], str]:
    """A ``relatedItem type=\"host\"`` as container fields, plus its genre."""
    fields: dict[str, Any] = {}
    title = ""
    genre = ""
    for child in element:
        name = _local(child.tag)
        if name == "titleInfo":
            found_host_title = _title_of(child, unsupported)
            title = title or found_host_title
        elif name == "genre":
            genre = genre or _text(child)
        elif name == "originInfo":
            for key, value in _origin_of(child, unsupported).items():
                fields.setdefault(key, value)
        elif name == "part":
            for key, value in _part_of(child, unsupported).items():
                fields.setdefault(key, value)
        elif name == "identifier":
            _identifier_into(fields, child, unsupported)
        else:
            unsupported[name] += 1
    if title:
        fields["container-title"] = title
    return fields, genre


def _part_of(element: ElementTree.Element, unsupported: Counter[str]) -> dict[str, Any]:
    """A host item's ``part`` as volume, issue and page range."""
    fields: dict[str, Any] = {}
    for child in element:
        name = _local(child.tag)
        if name == "detail":
            kind = (child.get("type") or "").strip().lower()
            number = _number_of(child, unsupported)
            if kind == "volume" and number:
                fields.setdefault("volume", number)
            elif kind == "issue" and number:
                fields.setdefault("issue", number)
            elif kind:
                unsupported[f"detail (type={kind})"] += 1
            else:
                unsupported["detail"] += 1
        elif name == "extent":
            if (child.get("unit") or "").strip().lower() in {"page", "pages"}:
                page = _page_of(child, unsupported)
                if page:
                    fields.setdefault("page", page)
            else:
                unsupported["extent"] += 1
        else:
            unsupported[name] += 1
    return fields


def _number_of(element: ElementTree.Element, unsupported: Counter[str]) -> str:
    """A ``detail`` block's ``number``."""
    number = ""
    for child in element:
        if _local(child.tag) == "number":
            number = number or _text(child)
        else:
            unsupported[_local(child.tag)] += 1
    return number


def _page_of(element: ElementTree.Element, unsupported: Counter[str]) -> str:
    """A page ``extent`` as ``start-end``, or whichever end it carries."""
    start = ""
    end = ""
    for child in element:
        name = _local(child.tag)
        if name == "start":
            start = start or _text(child)
        elif name == "end":
            end = end or _text(child)
        else:
            unsupported[name] += 1
    if start and end:
        return f"{start}-{end}"
    return start or end


def _identifier_into(
    fields: dict[str, Any], element: ElementTree.Element, unsupported: Counter[str]
) -> None:
    """Take a DOI, ISBN or ISSN from an ``identifier``; name any other kind in the report."""
    kind = (element.get("type") or "").strip().lower()
    value = _text(element)
    csl_name = _IDENTIFIERS.get(kind)
    if csl_name is None or not value:
        unsupported[f"identifier (type={kind})" if kind else "identifier"] += 1
        return
    fields.setdefault(csl_name, value)


def _location_into(
    fields: dict[str, Any], element: ElementTree.Element, unsupported: Counter[str]
) -> None:
    """Take a ``location/url``; name every other part of a ``location`` in the report."""
    for child in element:
        if _local(child.tag) == "url":
            url = _text(child)
            if url:
                fields.setdefault("URL", url)
        else:
            unsupported[_local(child.tag)] += 1


def _language_of(element: ElementTree.Element, unsupported: Counter[str]) -> str:
    """A ``language`` block's text, preferring a ``languageTerm type=\"text\"``."""
    if not any(isinstance(child.tag, str) for child in element):
        return _text(element)
    fallback = ""
    for child in element:
        if _local(child.tag) == "languageTerm":
            text = _text(child)
            kind = (child.get("type") or "").strip().lower()
            if kind in ("", "text"):
                return text
            fallback = fallback or text
        else:
            unsupported[_local(child.tag)] += 1
    return fallback


def _title_of(title_info: ElementTree.Element, unsupported: Counter[str]) -> str:
    """A primary ``titleInfo`` as one title string; a title variant is reported instead."""
    kind = (title_info.get("type") or "primary").strip().lower()
    if kind != "primary":
        unsupported[f"titleInfo (type={kind})"] += 1
        return ""
    title = ""
    subtitle = ""
    for child in title_info:
        name = _local(child.tag)
        if name == "title":
            title = _text(child)
        elif name == "subtitle":
            subtitle = _text(child)
        else:
            unsupported[name] += 1
    if title and subtitle:
        return f"{title}: {subtitle}"
    return title or subtitle


def _name_of(
    element: ElementTree.Element, unsupported: Counter[str]
) -> tuple[dict[str, str] | None, str]:
    """One ``name`` as a CSL name object, plus the role that decides the CSL field."""
    role = _role_of(element)
    if role not in _MAPPED_ROLES:
        unsupported[f"name (role={role})"] += 1
        return None, role

    family = ""
    given = ""
    bare: list[str] = []
    for child in element:
        name = _local(child.tag)
        if name == "namePart":
            kind = (child.get("type") or "").strip().lower()
            if kind == "family":
                family = _text(child)
            elif kind == "given":
                given = _text(child)
            elif kind:
                unsupported[f"namePart (type={kind})"] += 1
            else:
                bare.append(_text(child))
        elif name != "role":
            unsupported[name] += 1

    if family:
        person = {"family": family}
        if given:
            person["given"] = given
        return person, role
    if given:
        return {"literal": given}, role
    literal = " ".join(part for part in bare if part)
    return ({"literal": literal}, role) if literal else (None, role)


def _role_of(element: ElementTree.Element) -> str:
    """A name's ``role`` as a role word, lower-cased; empty when it names none."""
    for child in element:
        if _local(child.tag) != "role":
            continue
        for term in child:
            if _local(term.tag) == "roleTerm":
                value = _text(term).lower()
                if value:
                    return _ROLES.get(value, value)
    return ""


def _type_of(genres: list[str], resource: str, host_genre: str = "") -> str:
    """The CSL item type a record's genre, resource and host genre describe."""
    for genre in genres:
        mapped = _GENRE_TYPES.get(_normalise(genre))
        if mapped is not None:
            return mapped
    mapped_resource = _RESOURCE_TYPES.get(_normalise(resource))
    if mapped_resource is not None:
        return mapped_resource
    mapped_host = _CONTAINER_TYPES.get(_normalise(host_genre))
    if mapped_host is not None:
        return mapped_host
    return "article"


def _origin_of(element: ElementTree.Element, unsupported: Counter[str]) -> dict[str, Any]:
    """An ``originInfo`` block as issued date, publisher and place."""
    fields: dict[str, Any] = {}
    for child in element:
        name = _local(child.tag)
        if name == "dateIssued":
            parts = _date_parts(_text(child))
            if parts is not None and "issued" not in fields:
                fields["issued"] = {"date-parts": [parts]}
        elif name == "publisher":
            text = _text(child)
            if text:
                fields.setdefault("publisher", text)
        elif name == "place":
            place = _place_of(child, unsupported)
            if place:
                fields.setdefault("publisher-place", place)
        else:
            unsupported[name] += 1
    return fields


def _place_of(element: ElementTree.Element, unsupported: Counter[str]) -> str:
    """A ``place`` block's text, preferring a ``placeTerm type=\"text\"``."""
    fallback = ""
    for child in element:
        if _local(child.tag) == "placeTerm":
            text = _text(child)
            kind = (child.get("type") or "").strip().lower()
            if kind in ("", "text"):
                return text
            fallback = fallback or text
        else:
            unsupported[_local(child.tag)] += 1
    return fallback


def _date_parts(value: str) -> list[int] | None:
    """``YYYY``, ``YYYY-MM`` or ``YYYY-MM-DD`` as CSL date parts.

    A month or day outside its range is dropped rather than written into the record, so a
    catalogue's malformed ``2019-13-45`` still yields the year it claims.
    """
    match = _DATE.match(value.strip())
    if match is None:
        return None
    year = int(match.group("year"))
    month = match.group("month")
    day = match.group("day")
    if month is None:
        return [year]
    month_number = int(month)
    if not 1 <= month_number <= 12:
        return [year]
    if day is None:
        return [year, month_number]
    day_number = int(day)
    if not 1 <= day_number <= 31:
        return [year, month_number]
    return [year, month_number, day_number]


def _normalise(value: str) -> str:
    """A genre or resource literal as the lower-cased, single-spaced key the tables use."""
    return " ".join(value.lower().split())
