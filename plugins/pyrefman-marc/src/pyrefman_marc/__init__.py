"""Reading MARCXML catalogue extracts, the format library catalogues hand out."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from pathlib import Path
from typing import Any

from pyrefman.core.encoding import read_text
from pyrefman.core.importing import ImportedEntry
from pyrefman.core.selection import Signature

__all__ = ["MarcImporter", "entries_from_text"]

#: What an XML root says a MARCXML file is: a ``collection`` of records, or one ``record``.
_SIGNATURES = (
    Signature(kind="xml-root", value="collection"),
    Signature(kind="xml-root", value="record"),
)


class MarcImporter:
    """Reads MARCXML, the XML form of a catalogue record.

    Attributes
    ----------
    name : str
        ``"marc"``, recorded as the provenance source of every field it produces.
    extensions : tuple of str
        ``(".xml",)``.
    signatures : tuple of Signature
        The XML roots ``collection`` and ``record``, so a MARCXML file is claimed by its
        content when another importer also claims ``.xml``.
    """

    name = "marc"
    extensions: tuple[str, ...] = (".xml",)
    signatures: tuple[Signature, ...] = _SIGNATURES

    def sniff(self, head: str) -> bool:
        """Claim a catalogue's SRU answer, whose root no MARCXML signature names.

        A DNB export wraps the record in ``zs:searchRetrieveResponse`` rather than
        starting with ``collection`` or ``record``, so the root signatures never match.
        The envelope is claimed only when it also names MARCXML or the MARC21 slim
        namespace: an SRU answer for another schema belongs to another importer.

        Parameters
        ----------
        head : str
            The decoded head of the file, at most
            :data:`pyrefman.core.encoding.HEAD_BYTES`.

        Returns
        -------
        bool
            Whether the head is an SRU answer carrying MARCXML.
        """
        if _SRU_ROOT.search(head) is None:
            return False
        lowered = head.lower()
        return any(marker in lowered for marker in _MARC_MARKERS)

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        """Read one MARCXML file.

        Parameters
        ----------
        path : pathlib.Path
            The file to read.

        Returns
        -------
        entries : list of ImportedEntry
            One per record that carries a title, in document order.
        warnings : list of str
            What was skipped, guessed or left out.
        """
        try:
            text = read_text(path)
        except OSError as error:
            return [], [f"{path.name}: unreadable file ({error})"]
        entries, warnings = entries_from_text(text)
        return entries, [f"{path.name}: {warning}" for warning in warnings]


def entries_from_text(text: str) -> tuple[list[ImportedEntry], list[str]]:
    """Parse MARCXML that is already text.

    Parameters
    ----------
    text : str
        The whole document, already decoded.

    Returns
    -------
    entries : list of ImportedEntry
        One per record that carries a title, in document order.
    warnings : list of str
        What was skipped, guessed or left out, without a file name.
        :meth:`MarcImporter.load` prefixes each line with the name of the file it read.
    """
    try:
        root = _root_of(text)
    except ET.ParseError as error:
        return [], [f"not MARCXML ({error})"]

    records = _records_in(root)
    if not records:
        return [], ["no MARC record found"]

    entries: list[ImportedEntry] = []
    warnings: list[str] = []
    for position, element in enumerate(records, start=1):
        entry, notes = _read_record(_parse(element), position)
        warnings.extend(notes)
        if entry is not None:
            entries.append(entry)
    return entries, warnings


@dataclass
class _Record:
    """One MARC record, flattened out of its XML element.

    Attributes
    ----------
    leader : str
        The record's leader, empty when the record carries none.
    control : dict
        Control fields by tag, each with every value it was written with.
    fields : list of _Field
        Data fields in document order.
    """

    leader: str = ""
    control: dict[str, list[str]] = dataclass_field(default_factory=dict)
    fields: list[_Field] = dataclass_field(default_factory=list)

    def data(self, *tags: str) -> list[_Field]:
        """The data fields carrying one of ``tags``, in document order."""
        return [field for field in self.fields if field.tag in tags]


@dataclass
class _Field:
    """One MARC data field: its tag, its two indicators and its subfields.

    Attributes
    ----------
    tag : str
        The three-digit tag.
    ind1, ind2 : str
        The two indicators, as written.
    subfields : dict
        Subfield values by code, each code keeping every value.
    """

    tag: str
    ind1: str = " "
    ind2: str = " "
    subfields: dict[str, list[str]] = dataclass_field(default_factory=dict)

    def first(self, code: str) -> str:
        """The first non-empty value of a subfield code, or ``""``."""
        for value in self.subfields.get(code, []):
            text = value.strip()
            if text:
                return text
        return ""


#: The children that make an element a MARC record rather than an SRU envelope.
_RECORD_CHILDREN = frozenset({"leader", "controlfield", "datafield"})

#: A namespace prefix on an element name. A catalogue's SRU answer may use ``zs:`` and
#: ``marc:`` prefixes without declaring them, which a namespace-aware parser rejects.
_PREFIXED_TAG = re.compile(r"<(/?)([A-Za-z_][\w.-]*):")


#: A page range inside a 773 $g, which catalogues spell ``pages:447-473``, ``Seite …``
#: or with MARC's double hyphen, ``447--473``.
_PAGE = re.compile(r"\d+\s*(?:--|[-\u2013])\s*\d+|\d+")

#: An SRU answer's root element, optionally namespace-prefixed.
_SRU_ROOT = re.compile(r"<(?:[A-Za-z_][\w.-]*:)?searchRetrieveResponse\b")

#: What a MARCXML SRU answer carries that another schema's answer does not.
_MARC_MARKERS = ("marcxml", "marc21/slim")


def _root_of(text: str) -> ET.Element:
    """Parse the document, tolerating an undeclared namespace prefix on element names.

    A well-formed document is parsed as it is. When a parser rejects the prefixes — DNB
    sends ``zs:`` elements with no ``xmlns:zs`` at all — the prefixes are removed from
    element names and the document is parsed again.
    """
    try:
        return ET.fromstring(text)
    except ET.ParseError:
        return ET.fromstring(_PREFIXED_TAG.sub(r"<\1", text))


def _local(tag: object) -> str:
    """An element's name without its namespace."""
    return str(tag).rsplit("}", 1)[-1].rsplit(":", 1)[-1]


def _is_record(element: ET.Element) -> bool:
    """Whether an element is a MARC record rather than the wrapper around one."""
    return _local(element.tag) == "record" and any(
        _local(child.tag) in _RECORD_CHILDREN for child in element
    )


def _records_in(root: ET.Element) -> list[ET.Element]:
    """Every MARC record in the document, in document order."""
    if _is_record(root):
        return [root]
    return [element for element in root.iter() if _is_record(element)]


def _parse(element: ET.Element) -> _Record:
    """One record element as tags, subfields and values."""
    record = _Record()
    for child in element:
        name = _local(child.tag)
        if name == "leader":
            record.leader = (child.text or "").strip()
        elif name == "controlfield":
            tag = child.get("tag", "")
            record.control.setdefault(tag, []).append((child.text or "").strip())
        elif name == "datafield":
            subfields: dict[str, list[str]] = {}
            for subfield in child:
                if _local(subfield.tag) == "subfield":
                    code = subfield.get("code", "")
                    subfields.setdefault(code, []).append((subfield.text or "").strip())
            record.fields.append(
                _Field(
                    tag=child.get("tag", ""),
                    ind1=child.get("ind1", " "),
                    ind2=child.get("ind2", " "),
                    subfields=subfields,
                )
            )
    return record


def _read_record(record: _Record, position: int) -> tuple[ImportedEntry | None, list[str]]:
    """One record as an entry, or the reason it cannot become one."""
    title = _title(record)
    if not title:
        return None, [f"record {position}: no 245 $a title; skipped"]

    fields: dict[str, Any] = {"title": title}

    names = _names(record)
    if names:
        fields["author"] = names

    place, publisher, issued = _publication(record)
    if place:
        fields["publisher-place"] = place
    if publisher:
        fields["publisher"] = publisher
    if issued is not None:
        fields["issued"] = issued

    isbn = _isbn(record)
    if isbn:
        fields["ISBN"] = isbn

    issn = _issn(record)
    if issn:
        fields["ISSN"] = issn

    host = _host(record)
    if host:
        fields["container-title"] = host
    page = _page(record)
    if page:
        fields["page"] = page

    url = _first_value(record, "856", "u")
    if url:
        fields["URL"] = url

    abstract = _abstract(record)
    if abstract:
        fields["abstract"] = abstract

    statement = _statement_of_responsibility(record)
    if statement:
        fields["note"] = statement

    language = _language(record)
    if language:
        fields["language"] = language

    entry = ImportedEntry(key="", type=_type(record), fields=fields, source="marc")
    return entry, _notes(record, position)


#: The tags whose content becomes a CSL field; every other tag is named in the report.
_MAPPED_TAGS = frozenset(
    {"020", "022", "041", "100", "245", "260", "264", "520", "700", "773", "856", "008"}
)


def _notes(record: _Record, position: int) -> list[str]:
    """What the record carried and this mapping did not take, once per tag."""
    warnings: list[str] = []
    tags = set(record.control) | {field.tag for field in record.fields}
    unknown = sorted(tags - _MAPPED_TAGS)
    if unknown:
        warnings.append(f"record {position}: tag(s) not imported: {', '.join(unknown)}")
    extra_languages = _extra_language_codes(record)
    if extra_languages:
        warnings.append(
            f"record {position}: additional 041 $a language code(s) not imported: "
            f"{', '.join(extra_languages)}"
        )
    return warnings


def _title(record: _Record) -> str:
    """The 245 main title and subtitle, joined the way CSL cites them."""
    field = next(iter(record.data("245")), None)
    if field is None:
        return ""
    main = field.first("a")
    subtitle = field.first("b")
    if main and subtitle:
        return f"{main}: {subtitle}"
    return main or subtitle


def _names(record: _Record) -> list[dict[str, str]]:
    """The 100 main author and every 700 added author, as CSL names."""
    names: list[dict[str, str]] = []
    for field in record.data("100", "700"):
        name = _name(field.first("a"))
        if name is not None:
            names.append(name)
    return names


def _name(value: str) -> dict[str, str] | None:
    """One inverted MARC name, ``"Family, Given"``, as a CSL name object."""
    text = value.strip().rstrip(",")
    if not text:
        return None
    family, comma, given = text.partition(",")
    if not comma:
        return {"literal": text}
    name = {"family": family.strip()}
    if given.strip():
        name["given"] = given.strip()
    return name


def _publication(record: _Record) -> tuple[str, str, dict[str, Any] | None]:
    """Place, publisher and date from 260/264, the date falling back to 008.

    A 264 with ``ind2=1`` is the publication statement; ``ind2=4`` is a copyright notice
    and never supplies the year. A 260 has no such indicator and is taken as it is. The
    date is the first ``$c`` that yields a year, as the README promises.
    """
    place = ""
    publisher = ""
    dates: list[str] = []
    for field in record.data("260", "264"):
        if field.tag == "264" and field.ind2 != "1":
            continue
        place = place or field.first("a")
        publisher = publisher or field.first("b")
        value = field.first("c")
        if value:
            dates.append(value)
    if not any(_year(value) is not None for value in dates):
        for field in record.data("264"):
            if field.ind2 not in {"0", "2", "3"}:
                continue
            value = field.first("c")
            if value:
                dates.append(value)
    year = _first_year(dates) or _year(_control(record, "008")[7:11])
    issued = {"date-parts": [[year]]} if year else None
    return place, publisher, issued


def _first_year(values: list[str]) -> int | None:
    """The first four-digit year any of these date strings yields."""
    for value in values:
        year = _year(value)
        if year is not None:
            return year
    return None


def _year(value: str) -> int | None:
    """The first four-digit year in a date string, or ``None``."""
    match = re.search(r"\d{4}", value)
    if match is None:
        return None
    year = int(match.group(0))
    return year if 1000 <= year <= 2999 else None


def _control(record: _Record, tag: str) -> str:
    """A control field's first value, or ``""``."""
    values = record.control.get(tag, [])
    return values[0] if values else ""


def _first_value(record: _Record, tag: str, code: str) -> str:
    """The first non-empty value of one subfield code in one tag."""
    for field in record.data(tag):
        value = field.first(code)
        if value:
            return value
    return ""


def _host(record: _Record) -> str:
    """The host item's title from a 773, which CSL records as the container."""
    return _first_value(record, "773", "t")


def _page(record: _Record) -> str:
    """The page range a 773 spells out, ``"pages:447-473"`` or ``"Seite 447-473"``."""
    for field in record.data("773"):
        match = _PAGE.search(field.first("g"))
        if match is not None:
            return match.group(0).replace("--", "-")
    return ""


def _issn(record: _Record) -> str:
    """The record's ISSN: 022, or the host item's 773 $x when the record carries none."""
    values = [field.first("a") for field in record.data("022")]
    values = [value for value in values if value]
    if not values:
        values = [field.first("x") for field in record.data("773")]
        values = [value for value in values if value]
    return ", ".join(dict.fromkeys(values))


def _abstract(record: _Record) -> str:
    """Every 520 abstract, joined into the one string CSL keeps."""
    parts = [field.first("a") for field in record.data("520")]
    return " ".join(part for part in parts if part)


def _statement_of_responsibility(record: _Record) -> str:
    """245 $c, which CSL has no field of its own for and keeps as a note."""
    values = [field.first("c") for field in record.data("245")]
    return " ".join(value for value in values if value)


def _isbn(record: _Record) -> str:
    """The record's ISBN, preferring an ISBN-13 over an ISBN-10 whatever the order."""
    written = [field.first("a") or field.first("9") for field in record.data("020")]
    values = [value for value in written if value]
    for value in values:
        if len(re.sub(r"[^0-9Xx]", "", value)) == 13:
            return value
    return values[0] if values else ""


#: MARC language codes, narrowed to the two-letter tag CSL records.
_LANGUAGES = {
    "ara": "ar",
    "chi": "zh",
    "zho": "zh",
    "cze": "cs",
    "ces": "cs",
    "dan": "da",
    "dut": "nl",
    "nld": "nl",
    "eng": "en",
    "fin": "fi",
    "fre": "fr",
    "fra": "fr",
    "ger": "de",
    "deu": "de",
    "gre": "el",
    "ell": "el",
    "heb": "he",
    "hun": "hu",
    "ita": "it",
    "jpn": "ja",
    "kor": "ko",
    "lat": "la",
    "nor": "no",
    "pol": "pl",
    "por": "pt",
    "rus": "ru",
    "spa": "es",
    "swe": "sv",
    "tur": "tr",
}


def _language(record: _Record) -> str:
    """The 041 language code, falling back to the one 008 carries.

    A 008 is fixed-width and its language sits at positions 35-37. A catalogue export may
    carry a shorter one, DNB's fixtures do, so a known MARC code is then looked for in the
    field; a blank result means the record names no language. Additional 041 ``$a`` codes
    have no CSL field of their own and are named in the report by :func:`_notes`.
    """
    for field in record.data("041"):
        code = field.first("a")
        if code:
            return _LANGUAGES.get(code.lower(), code)
    fixed = _control(record, "008")
    code = fixed[35:38].strip() if len(fixed) >= 38 else ""
    if not code:
        for token in reversed(re.findall(r"[A-Za-z]{3}", fixed)):
            if token.lower() in _LANGUAGES:
                code = token
                break
    return _LANGUAGES.get(code.lower(), code) if code else ""


def _extra_language_codes(record: _Record) -> list[str]:
    """Every 041 ``$a`` after the first, which is the one CSL's ``language`` maps."""
    codes = [
        value.strip()
        for field in record.data("041")
        for value in field.subfields.get("a", [])
        if value.strip()
    ]
    return list(dict.fromkeys(codes[1:]))


def _type(record: _Record) -> str:
    """The CSL item type the leader's bibliographic level and host item imply."""
    level = record.leader[7] if len(record.leader) > 7 else ""
    if _host(record):
        return "article-journal" if level in {"a", "b"} else "chapter"
    if level in {"m", "c"}:
        return "book"
    return "article"
