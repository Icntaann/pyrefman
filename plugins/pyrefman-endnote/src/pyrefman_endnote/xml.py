"""Reading the XML half of an EndNote export.

An EndNote XML export is ``<xml><records><record>``; every value may sit in a ``<style>``
wrapper, so text is collected recursively rather than read from ``element.text``.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import Any

from pyrefman.core.importing import ImportedEntry

#: Runs of whitespace inside a value collapse to one space, the shape the fields have.
_SPACES = re.compile(r"\s+")

#: A four-digit year, wherever it sits in a date string.
_YEAR = re.compile(r"(?<!\d)(\d{4})(?!\d)")

#: ``ref-type`` names, lower-cased, onto the CSL item type they mean.
_REF_TYPE_NAMES = {
    "artwork": "graphic",
    "book": "book",
    "book section": "chapter",
    "conference paper": "paper-conference",
    "conference proceedings": "paper-conference",
    "dataset": "dataset",
    "edited book": "book",
    "electronic article": "article-journal",
    "electronic book": "book",
    "electronic book section": "chapter",
    "generic": "article",
    "journal article": "article-journal",
    "magazine article": "article-magazine",
    "manuscript": "manuscript",
    "map": "map",
    "newspaper article": "article-newspaper",
    "patent": "patent",
    "report": "report",
    "thesis": "thesis",
    "unpublished work": "manuscript",
    "web page": "webpage",
}

#: ``ref-type`` numbers, the EndNote 8 numbering Zotero and JabRef share. A number is only
#: consulted when the name is one this reader does not know.
_REF_TYPE_NUMBERS = {
    "2": "graphic",
    "3": "motion_picture",
    "4": "bill",
    "5": "chapter",
    "6": "book",
    "7": "legal_case",
    "8": "book",
    "9": "software",
    "10": "paper-conference",
    "12": "webpage",
    "13": "document",
    "14": "hearing",
    "17": "article-journal",
    "19": "article-magazine",
    "20": "map",
    "21": "motion_picture",
    "23": "article-newspaper",
    "24": "manuscript",
    "25": "patent",
    "26": "personal_communication",
    "27": "report",
    "28": "book",
    "31": "legislation",
    "32": "thesis",
    "34": "manuscript",
    "36": "manuscript",
    "37": "graphic",
    "38": "graphic",
    "39": "graphic",
    "43": "article-journal",
    "44": "book",
    "45": "webpage",
    "46": "bill",
    "47": "paper-conference",
    "48": "webpage",
    "49": "book",
    "50": "report",
    "51": "book",
    "52": "entry-dictionary",
    "53": "entry-encyclopedia",
    "54": "report",
    "55": "webpage",
    "56": "post-weblog",
    "57": "book",
    "58": "report",
    "59": "report",
    "60": "chapter",
    "61": "musical_score",
}

#: Bookkeeping about the export, not about the work. Naming these as unmapped would bury
#: the elements a reader actually lost.
_BOOKKEEPING = frozenset({"database", "source-app", "rec-number", "foreign-keys"})

#: Record children read straight into a CSL field of the same meaning.
_PLAIN = {
    "pages": "page",
    "volume": "volume",
    "publisher": "publisher",
    "pub-location": "publisher-place",
    "abstract": "abstract",
    "isbn": "ISBN",
    "electronic-resource-num": "DOI",
}

#: Elements whose text fills one field; ``issue`` falls back to ``number``.
_ISSUE_ELEMENTS = ("issue", "number")


def read_xml(text: str, filename: str) -> tuple[list[ImportedEntry], list[str]]:
    """Read the records of an EndNote XML export.

    Parameters
    ----------
    text : str
        The whole file, already decoded.
    filename : str
        The file's name, prefixed to every report line so a directory import says which
        file a line came from.

    Returns
    -------
    entries : list of ImportedEntry
        One per record that carries a title, in file order.
    warnings : list of str
        Records that were skipped and why, an unrecognised ``ref-type``, and one line
        naming every element outside the mapped set.
    """
    try:
        root = ET.fromstring(text)
    except ET.ParseError as error:
        return [], [f"{filename}: unreadable XML ({error})"]

    records = _first_child(root, "records")
    if _local(root.tag) != "xml" or records is None:
        return [], [
            f"{filename}: not an EndNote XML export (no <records> under <{_local(root.tag)}>)"
        ]

    entries: list[ImportedEntry] = []
    warnings: list[str] = []
    unmapped: set[str] = set()
    for position, element in enumerate(_children(records, "record"), start=1):
        entry, notes, unknown = _record(element, position, filename)
        warnings.extend(notes)
        unmapped |= unknown
        if entry is not None:
            entries.append(entry)
    if unmapped:
        warnings.append(f"{filename}: unmapped element(s): {', '.join(sorted(unmapped))}")
    return entries, warnings


def _record(
    element: ET.Element, position: int, filename: str
) -> tuple[ImportedEntry | None, list[str], set[str]]:
    """One ``<record>`` as an entry, or the reason it cannot become one."""
    where = f"{filename}: record {position}"
    unknown: set[str] = set()
    plain: dict[str, str] = {}
    key = ""
    ref_name = ""
    ref_number = ""
    authors: list[dict[str, str]] = []
    editors: list[dict[str, str]] = []
    keywords: list[str] = []
    urls: list[str] = []
    title = ""
    container = ""
    year = ""
    pub_date = ""

    for child in element:
        tag = _local(child.tag)
        if tag in _BOOKKEEPING:
            continue
        if tag == "ref-type":
            ref_name = (child.get("name") or "").strip()
            ref_number = _text(child)
        elif tag == "contributors":
            authors, editors, extra = _contributors(child)
            unknown |= extra
        elif tag == "titles":
            title, found, extra = _titles(child)
            container = found or container
            unknown |= extra
        elif tag in {"periodical", "alt-periodical"}:
            container = container or _text(_first_child(child, "full-title"))
        elif tag == "dates":
            year, pub_date, extra = _dates(child)
            unknown |= extra
        elif tag == "keywords":
            keywords = [text for text in map(_text, _children(child, "keyword")) if text]
        elif tag == "urls":
            urls.extend(_urls(child))
        elif tag in _PLAIN:
            plain[_PLAIN[tag]] = _text(child)
        elif tag in _ISSUE_ELEMENTS:
            plain.setdefault("issue", _text(child))
        elif tag == "label":
            key = _text(child)
        else:
            unknown.add(tag)

    if not title:
        return None, [f"{where}: no title; skipped"], unknown

    entry_type, type_notes = _type_of(ref_name, ref_number, where)
    fields: dict[str, Any] = {"title": title}
    if authors:
        fields["author"] = authors
    if editors:
        fields["editor"] = editors
    for name, value in plain.items():
        if value:
            fields[name] = value
    if container:
        fields["container-title"] = container
    if keywords:
        fields["keyword"] = ", ".join(keywords)
    if urls:
        fields["URL"] = urls[0]
    issued = _issued(year, pub_date)
    if issued is not None:
        fields["issued"] = issued

    custom = {"date": pub_date} if pub_date else {}
    entry = ImportedEntry(key=key, type=entry_type, fields=fields, custom=custom)
    return entry, type_notes, unknown


def _type_of(name: str, number: str, where: str) -> tuple[str, list[str]]:
    """The CSL type a ``ref-type`` names, preferring the name over the number."""
    csl_type = _REF_TYPE_NAMES.get(_SPACES.sub(" ", name).strip().lower())
    if csl_type is not None:
        return csl_type, []
    note = f"{where}: unknown ref-type name {name!r}"
    csl_type = _REF_TYPE_NUMBERS.get(number.strip())
    if csl_type is not None:
        return csl_type, [f"{note}; typed by number {number.strip()}"]
    return "article", [f"{note}; imported as article"]


def _contributors(
    element: ET.Element,
) -> tuple[list[dict[str, str]], list[dict[str, str]], set[str]]:
    """Authors and secondary authors as CSL names; other contributor groups are named."""
    authors: list[dict[str, str]] = []
    editors: list[dict[str, str]] = []
    unknown: set[str] = set()
    for group in element:
        tag = _local(group.tag)
        names = [name for name in map(_name, map(_text, _children(group, "author"))) if name]
        if tag == "authors":
            authors.extend(names)
        elif tag == "secondary-authors":
            editors.extend(names)
        else:
            unknown.add(tag)
    return authors, editors, unknown


def _titles(element: ET.Element) -> tuple[str, str, set[str]]:
    """Own title, container title and the title slots this reader does not map."""
    title = _text(_first_child(element, "title"))
    container = _text(_first_child(element, "secondary-title")) or _text(
        _first_child(element, "alt-title")
    )
    known = {"title", "secondary-title", "alt-title"}
    unknown = {_local(child.tag) for child in element if _local(child.tag) not in known}
    return title, container, unknown


def _dates(element: ET.Element) -> tuple[str, str, set[str]]:
    """``<year>`` and ``<pub-dates><date>``, kept apart; other date slots are named."""
    year = _text(_first_child(element, "year"))
    pub_dates = _first_child(element, "pub-dates")
    date = _text(_first_child(pub_dates, "date")) if pub_dates is not None else ""
    unknown = {
        _local(child.tag) for child in element if _local(child.tag) not in {"year", "pub-dates"}
    }
    if pub_dates is not None:
        unknown |= {_local(child.tag) for child in pub_dates if _local(child.tag) != "date"}
    return year, date, unknown


def _issued(year: str, pub_date: str) -> dict[str, list[list[int]]] | None:
    """The year to issue, from ``<year>`` or failing that a year inside the pub date."""
    for candidate in (year, pub_date):
        match = _YEAR.search(candidate)
        if match is not None:
            return {"date-parts": [[int(match.group(1))]]}
    return None


def _urls(element: ET.Element) -> list[str]:
    """The work's URLs, related and web links before the file URLs of an attachment."""
    found: list[str] = []
    for kind in ("related-urls", "web-urls"):
        for group in _children(element, kind):
            found.extend(value for value in map(_text, _children(group, "url")) if value)
    return found


def _name(value: str) -> dict[str, str]:
    """One EndNote ``Family, Given`` author as a CSL name object."""
    family, comma, given = value.partition(",")
    if not comma:
        return {"literal": value} if value else {}
    name = {"family": family.strip()}
    if given.strip():
        name["given"] = given.strip()
    return name if name["family"] else {}


def _text(element: ET.Element | None) -> str:
    """All text under an element, ``<style>`` wrappers included, whitespace collapsed."""
    if element is None:
        return ""
    return _SPACES.sub(" ", "".join(element.itertext())).strip()


def _local(tag: object) -> str:
    """An element's name without its namespace prefix."""
    text = tag if isinstance(tag, str) else ""
    return text.rsplit("}", 1)[-1].rsplit(":", 1)[-1]


def _children(element: ET.Element, name: str) -> list[ET.Element]:
    """Every direct child with this local name."""
    return [child for child in element if _local(child.tag) == name]


def _first_child(element: ET.Element | None, name: str) -> ET.Element | None:
    """The first direct child with this local name, or ``None``."""
    if element is None:
        return None
    return next((child for child in element if _local(child.tag) == name), None)
