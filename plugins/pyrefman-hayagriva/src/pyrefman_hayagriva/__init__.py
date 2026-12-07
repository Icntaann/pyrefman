"""Hayagriva bibliography files in and out, for Typst documents.

Hayagriva is the bibliography format Typst reads: a YAML mapping from citation key to an
entry, whose ``type`` names the kind of work and whose ``parent`` describes the journal,
book or repository the work sits in. This plugin maps that dialect onto CSL and back: the
importer turns a file into records, and the exporter turns records into the same file shape
so a Typst document can cite the library without a hand-written bibliography.

Hayagriva and CSL YAML share ``.yaml``, so the file's content decides. The signature is a
column-zero citation key followed by an indented ``type:`` line — the shape a tool's export
has, not a single indented ``type:``, which JabRef's CSL YAML writes too. When this plugin
is installed alone, a CSL YAML file is recognised inside :meth:`HayagrivaImporter.load` and
named in the report rather than read as an empty bibliography.
"""

from __future__ import annotations

import datetime
import re
from pathlib import Path
from typing import Any

import yaml

from pyrefman.core.encoding import read_text
from pyrefman.core.importing import ImportedEntry
from pyrefman.core.model import Reference
from pyrefman.core.selection import Signature

__all__ = ["HayagrivaExporter", "HayagrivaImporter"]

#: A keyed Hayagriva entry: a column-zero citation key, then an indented ``type:`` line.
_SIGNATURE = r"(?m)^[A-Za-z0-9][A-Za-z0-9_.\"'-]*:[ \t]*\r?\n[ \t]+type:[ \t]*\S"

#: Hayagriva's entry types, lower-cased, onto the CSL item type they mean. Anything else is
#: named in the report and imported as ``article``.
_TYPES = {
    "article": "article",
    "book": "book",
    "chapter": "chapter",
    "web": "webpage",
    "report": "report",
    "thesis": "thesis",
    "software": "software",
}

#: A generic ``Article``'s parent kind, lower-cased, onto the CSL type it means. The
#: exporter writes these kinds for the specific article types, so a round trip recovers
#: the type; a generic ``article`` writes ``Misc`` and stays ``article``.
_ARTICLE_PARENTS = {
    "periodical": "article-journal",
    "newspaper": "article-newspaper",
    "proceedings": "paper-conference",
    "conference": "paper-conference",
}

#: Plain Hayagriva fields and the CSL field each one fills.
_FIELDS = {
    "note": "note",
    "location": "publisher-place",
    "edition": "edition",
    "volume": "volume",
    "issue": "issue",
    "publisher": "publisher",
}

#: ``serial-number``'s named parts, lower-cased, onto CSL's identifiers.
_SERIALS = {"doi": "DOI", "isbn": "ISBN", "issn": "ISSN"}

#: The top-level keys this importer understands; anything else is named in the report.
_KNOWN = frozenset(
    {
        "type",
        "title",
        "author",
        "editor",
        "date",
        "url",
        "serial-number",
        "page-range",
        "parent",
        *_FIELDS,
    }
)

_SPACES = re.compile(r"\s+")
_DATE_SEPARATORS = re.compile(r"[-/.]")

#: A CSL YAML root behind optional comments, blank lines and a ``---`` marker, the other
#: dialect. The marker may sit behind comments too, the spelling the CSL YAML importer now
#: claims for itself; this copy keeps a root it misses from being claimed as Hayagriva.
_CSL_ROOT = re.compile(
    r"(?:[ \t]*(?:#[^\r\n]*)?\r?\n)*"
    r"(?:---[ \t]*\r?\n)?"
    r"(?:[ \t]*(?:#[^\r\n]*)?\r?\n)*"
    r"[ \t]*references:[ \t]*(?:\[\])?[ \t]*(?:\r?\n|$)"
)


class HayagrivaImporter:
    """Reads a Hayagriva bibliography: a mapping of citation key to entry.

    Parameters
    ----------
    None

    Attributes
    ----------
    name : str
        ``"hayagriva"``, recorded as the provenance source of every field it produces.
    extensions : tuple of str
        ``(".yaml",)``.
    signatures : tuple of Signature
        One anchored regex for a column-zero citation key followed by an indented
        ``type:`` mapping, the shape a real tool's Hayagriva file has.
    priority : int
        ``-1``: lower than CSL YAML's ``0``, because the two formats share ``.yaml`` and a
        contested file must never end in a tie.
    """

    name = "hayagriva"
    extensions: tuple[str, ...] = (".yaml",)
    signatures: tuple[Signature, ...] = (Signature(kind="regex", value=_SIGNATURE),)
    priority = -1

    def sniff(self, head: str) -> bool:
        """Claim a contested ``.yaml`` that no signature recognised, except a CSL root.

        The fallback exists so a ``.yaml`` that is neither dialect is reported rather
        than raising out of selection. It is only asked after every signature failed, so
        a CSL YAML file whose root sits behind comments is declined here and read by the
        CSL YAML importer's own sniff instead.

        Parameters
        ----------
        head : str
            The decoded head of the file, at most
            :data:`pyrefman.core.encoding.HEAD_BYTES`.

        Returns
        -------
        bool
            ``False`` for an empty head and for a ``references:`` root after optional
            comments, blank lines and a ``---`` marker — the CSL YAML importer's own
            signature and sniff cover that one. ``True`` otherwise, so the file reaches
            :meth:`load` and is named there.
        """
        if not head.strip():
            return False
        return _CSL_ROOT.match(head) is None

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        """Read one Hayagriva file.

        Parameters
        ----------
        path : pathlib.Path
            The file to read. It is decoded by
            :func:`pyrefman.core.encoding.read_text`, so UTF-16, Windows-1252 and a
            byte-order mark are read the way every other importer reads them.

        Returns
        -------
        entries : list of ImportedEntry
            One per keyed entry that carries a ``type``, in file order. An unwrapped
            single entry — ``type:`` at column zero, as Papis writes — is read too, with
            the key left for the manager to derive.
        warnings : list of str
            What was skipped, guessed or left out, with the file name. A CSL YAML file is
            named as such; a file that is neither dialect names both instead of raising.

        Notes
        -----
        Nothing raises for the content. An unknown entry type becomes ``article`` and is
        reported; an unknown field is named and not taken, so a file with extra Hayagriva
        keys still imports its bibliographic data.
        """
        try:
            text = read_text(path)
        except OSError as error:
            return [], [f"{path.name}: unreadable file ({error})"]

        try:
            document = yaml.safe_load(text)
        except yaml.YAMLError as error:
            return [], [_neither_dialect(path.name, f"not YAML ({error})")]

        if not isinstance(document, dict):
            return [], [_neither_dialect(path.name, _shape_of(document))]
        if "references" in document:
            return [], [
                (
                    f"{path.name}: looks like CSL YAML, not Hayagriva YAML; "
                    "the CSL YAML importer reads that format"
                )
            ]

        if _is_single_entry(document):
            single, single_warnings = _read_entry("", document, path.name, 1)
            return single, single_warnings

        keyed = [(key, value) for key, value in document.items() if isinstance(value, dict)]
        if not keyed:
            return [], [_neither_dialect(path.name, "no entry with a 'type:' mapping")]

        entries: list[ImportedEntry] = []
        warnings: list[str] = []
        for position, (key, item) in enumerate(document.items(), start=1):
            if not isinstance(item, dict):
                warnings.append(f"{path.name}: entry {key!r}: not a mapping, skipped")
                continue
            read, notes = _read_entry(str(key), item, path.name, position)
            warnings.extend(notes)
            entries.extend(read)
        return entries, warnings


def _is_single_entry(document: dict[Any, Any]) -> bool:
    """Whether the document is one unwrapped entry rather than a mapping of entries."""
    return isinstance(document.get("type"), str)


def _read_entry(
    key: str, item: dict[Any, Any], filename: str, position: int
) -> tuple[list[ImportedEntry], list[str]]:
    """One keyed entry as an entry, with the reasons it could not be a complete one."""
    where = key or f"item {position}"
    raw_type = item.get("type")
    if not isinstance(raw_type, str) or not raw_type.strip():
        return [], [f"{filename}: entry {where}: no type, skipped — Hayagriva requires one"]

    notes: list[str] = []
    entry_type = _TYPES.get(raw_type.strip().lower())
    if entry_type is None:
        entry_type = "article"
        notes.append(f"{filename}: entry {where}: unknown type {raw_type!r}, imported as article")
    elif entry_type == "article":
        refined = _ARTICLE_PARENTS.get(_parent_kind_of(item.get("parent")) or "")
        if refined is not None:
            entry_type = refined

    fields: dict[str, Any] = {}
    title = _text_of(item.get("title"))
    if title:
        fields["title"] = title
    url = _text_of(item.get("url"))
    if url:
        fields["URL"] = url
    for name, csl_name in _FIELDS.items():
        value = _scalar_text(item.get(name))
        if value:
            fields[csl_name] = value
    page_range = _scalar_text(item.get("page-range"))
    if page_range:
        fields["page"] = page_range.replace("--", "-")

    for name in ("author", "editor"):
        names = _names_of(item.get(name))
        if names:
            fields[name] = names

    issued = _date_of(item.get("date"))
    if issued is not None:
        fields["issued"] = issued
    elif item.get("date") is not None:
        notes.append(f"{filename}: entry {where}: date is not a date, left out")

    serial_fields, serial_unknown = _serial_fields(item.get("serial-number"))
    fields.update(serial_fields)
    if serial_unknown:
        notes.append(
            f"{filename}: entry {where}: unknown serial-number part(s) not imported: "
            f"{', '.join(sorted(serial_unknown))}"
        )

    container, parent_publisher = _parent_fields(item.get("parent"))
    if container and "container-title" not in fields:
        fields["container-title"] = container
    if parent_publisher and "publisher" not in fields:
        fields["publisher"] = parent_publisher

    unknown = sorted(set(item) - _KNOWN)
    if unknown:
        notes.append(
            f"{filename}: entry {where}: unknown field(s) not imported: {', '.join(unknown)}"
        )

    entry = ImportedEntry(
        key=_SPACES.sub("-", key.strip()) if key.strip() else "",
        type=entry_type,
        fields=fields,
        source="hayagriva",
    )
    return [entry], notes


def _text_of(value: Any) -> str | None:
    """A Hayagriva string or formatted-text mapping as one string."""
    if isinstance(value, str):
        return value.strip() or None
    if isinstance(value, dict):
        for name in ("value", "short"):
            inner = value.get(name)
            if isinstance(inner, str) and inner.strip():
                return inner.strip()
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    return None


def _scalar_text(value: Any) -> str | None:
    """A scalar as a string, as CSL stores volume, issue and the like."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, str | int | float):
        return str(value).strip() or None
    return None


def _names_of(value: Any) -> list[dict[str, str]]:
    """Hayagriva's name forms as CSL name objects.

    A string is either ``"Family, Given"`` or a single name, which becomes a literal — the
    shape a corporate author needs. ``{given-name, name}`` is the format's name mapping.
    """
    if isinstance(value, str | dict):
        items: list[Any] = [value]
    elif isinstance(value, list):
        items = value
    else:
        return []

    names: list[dict[str, str]] = []
    for item in items:
        if isinstance(item, str):
            name = _name_of_string(item)
            if name is not None:
                names.append(name)
        elif isinstance(item, dict):
            family = item.get("name")
            given = item.get("given-name")
            if isinstance(family, str) and family.strip():
                name = {"family": family.strip()}
                if isinstance(given, str) and given.strip():
                    name["given"] = given.strip()
                names.append(name)
            elif isinstance(given, str) and given.strip():
                names.append({"literal": given.strip()})
    return names


def _name_of_string(value: str) -> dict[str, str] | None:
    """One ``"Family, Given"`` string as a CSL name object, or a literal name."""
    text = value.strip()
    if not text:
        return None
    family, comma, given = text.partition(",")
    if not comma:
        return {"literal": text}
    name = {"family": family.strip()}
    if given.strip():
        name["given"] = given.strip()
    return name


def _date_of(value: Any) -> dict[str, Any] | None:
    """A year integer, a YAML date or an ISO-ish string as CSL ``date-parts``."""
    if isinstance(value, datetime.datetime):
        return {"date-parts": [[value.year, value.month, value.day]]}
    if isinstance(value, datetime.date):
        return {"date-parts": [[value.year, value.month, value.day]]}
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return {"date-parts": [[value]]} if value else None
    if isinstance(value, str):
        parts = [
            int(piece)
            for piece in _DATE_SEPARATORS.split(value.strip().lstrip("~"))
            if piece.isdigit() and int(piece)
        ][:3]
        return {"date-parts": [parts]} if parts else None
    return None


def _serial_fields(value: Any) -> tuple[dict[str, str], list[str]]:
    """``serial-number`` as CSL identifiers, plus the parts that have no CSL field."""
    if isinstance(value, dict):
        found: dict[str, str] = {}
        unknown: list[str] = []
        for name, part in value.items():
            csl_name = _SERIALS.get(str(name).lower())
            text = _scalar_text(part)
            if csl_name is None:
                unknown.append(str(name))
            elif text:
                found[csl_name] = text
        return found, unknown
    text = _scalar_text(value)
    return ({"number": text} if text else {}), []


def _parent_fields(value: Any) -> tuple[str | None, str | None]:
    """The first parent's title and publisher: the work's venue and who published it."""
    parents = value if isinstance(value, list) else [value]
    container: str | None = None
    publisher: str | None = None
    for parent in parents:
        if not isinstance(parent, dict):
            continue
        if container is None:
            container = _text_of(parent.get("title"))
        if publisher is None:
            publisher = _text_of(parent.get("publisher"))
        if container and publisher:
            break
    return container, publisher


def _parent_kind_of(value: Any) -> str | None:
    """The first parent's ``type``, lower-cased, or ``None`` when no parent names one."""
    parents = value if isinstance(value, list) else [value]
    for parent in parents:
        if isinstance(parent, dict):
            kind = parent.get("type")
            if isinstance(kind, str) and kind.strip():
                return kind.strip().lower()
    return None


def _neither_dialect(filename: str, reason: str) -> str:
    """Say that a file is neither Hayagriva nor CSL YAML, naming both."""
    return (
        f"{filename}: neither Hayagriva YAML (keyed entries with a 'type:') nor CSL YAML "
        f"(a 'references:' root): {reason}"
    )


def _shape_of(document: Any) -> str:
    """A short phrase for what the document held instead of a mapping."""
    if document is None:
        return "an empty document"
    if isinstance(document, list):
        return "a YAML sequence, not a mapping"
    return f"a YAML {type(document).__name__}, not a mapping"


#: CSL item types onto the Hayagriva type name they mean. A type outside this map is
#: written as ``Misc``, Hayagriva's catch-all, rather than mislabelled as a journal article.
_CSL_TYPES = {
    "article": "Article",
    "article-journal": "Article",
    "article-magazine": "Article",
    "article-newspaper": "Article",
    "paper-conference": "Article",
    "review": "Article",
    "review-book": "Article",
    "book": "Book",
    "collection": "Book",
    "chapter": "Chapter",
    "entry": "Chapter",
    "entry-dictionary": "Chapter",
    "entry-encyclopedia": "Chapter",
    "webpage": "Web",
    "post": "Web",
    "post-weblog": "Web",
    "report": "Report",
    "thesis": "Thesis",
    "software": "Software",
    "misc": "Misc",
}

#: What kind of container a parent block describes, by the CSL type it came from.
_PARENT_TYPES = {
    "article-journal": "Periodical",
    "article-magazine": "Periodical",
    "article-newspaper": "Newspaper",
    "review": "Periodical",
    "review-book": "Periodical",
    "paper-conference": "Proceedings",
    "chapter": "Book",
    "entry": "Book",
    "entry-dictionary": "Book",
    "entry-encyclopedia": "Book",
}

#: Plain CSL fields onto the Hayagriva field each one fills, in the order they are written.
_EXPORT_FIELDS = (
    ("note", "note"),
    ("publisher-place", "location"),
    ("edition", "edition"),
    ("volume", "volume"),
    ("issue", "issue"),
)

#: The identifiers Hayagriva keeps under ``serial-number``, in writing order.
_SERIAL_NUMBERS = (("DOI", "doi"), ("ISBN", "isbn"), ("ISSN", "issn"))

#: A page range's separator: one or more hyphens or dashes, with optional spaces.
_PAGE_SEPARATOR = re.compile(r"\s*[-–—]+\s*")


class HayagrivaExporter:
    """Writes references as Hayagriva YAML, the bibliography format Typst reads.

    Every record becomes one top-level entry keyed by its citation key, in the order the
    library lists them. The type is written from the CSL item type, names as the strings
    the importer reads back (``"Family, Given"``, or a literal for a corporate author),
    and a container becomes a ``parent`` block carrying its title and publisher. A page
    range uses Hayagriva's double hyphen and a date keeps the record's precision.

    Parameters
    ----------
    None

    Attributes
    ----------
    name : str
        ``"hayagriva"``, the format name ``export_to`` asks for.
    extensions : tuple of str
        ``(".yaml",)``.
    """

    name = "hayagriva"
    extensions: tuple[str, ...] = (".yaml",)

    def write(self, references: list[Reference], path: Path) -> Path:
        """Write references to a Hayagriva YAML file.

        Parameters
        ----------
        references : list of Reference
            The records to write, in the order given.
        path : pathlib.Path
            The file to write. Overwritten if it exists; UTF-8, so a non-ASCII title is
            kept rather than escaped.

        Returns
        -------
        pathlib.Path
            The file that was written, so a caller can chain or assert on it.

        Notes
        -----
        The mapping is written in record order and each entry's keys in a fixed order, so
        the same library always produces the same bytes. Titles and other values are
        quoted by the YAML writer where the syntax needs it, which keeps a title with a
        colon, a hash or a quote valid YAML without losing a character.
        """
        document = {reference.citation_key: _entry_of(reference) for reference in references}
        text = yaml.safe_dump(
            document,
            allow_unicode=True,
            default_flow_style=False,
            sort_keys=False,
            width=4096,
        )
        path.write_text(text, encoding="utf-8")
        return path


def _entry_of(reference: Reference) -> dict[str, Any]:
    """One reference as a Hayagriva entry, with the fields it actually carries."""
    hayagriva_type = _CSL_TYPES.get(reference.type, "Misc")
    entry: dict[str, Any] = {"type": hayagriva_type}

    title = _field_text(reference, "title")
    if title:
        entry["title"] = title

    for name in ("author", "editor"):
        names = _export_names(reference.fields.get(name))
        if names:
            entry[name] = names

    issued = _export_date(reference)
    if issued is not None:
        entry["date"] = issued

    page = _field_text(reference, "page")
    if page:
        entry["page-range"] = _PAGE_SEPARATOR.sub("--", page)

    serial = _serial_number(reference)
    if serial is not None:
        entry["serial-number"] = serial

    url = _field_text(reference, "URL")
    if url:
        entry["url"] = url

    for csl_name, hayagriva_name in _EXPORT_FIELDS:
        value = _field_text(reference, csl_name)
        if value:
            entry[hayagriva_name] = value

    container = _field_text(reference, "container-title")
    publisher = _field_text(reference, "publisher")
    if container:
        parent: dict[str, Any] = {
            "type": _PARENT_TYPES.get(reference.type, _parent_type(hayagriva_type)),
            "title": container,
        }
        if publisher:
            parent["publisher"] = publisher
        entry["parent"] = parent
    elif publisher:
        entry["publisher"] = publisher

    return entry


def _parent_type(hayagriva_type: str) -> str:
    """The parent kind for a container when the CSL type does not name one.

    A generic ``Article`` gets ``Misc`` rather than ``Periodical``: the importer refines
    ``Article`` by a ``Periodical`` parent into ``article-journal``, which would lose the
    record's own type. The specific article types name their parent in
    :data:`_PARENT_TYPES`.
    """
    if hayagriva_type in {"Book", "Chapter"}:
        return "Book"
    return "Misc"


def _field_text(reference: Reference, name: str) -> str:
    """A scalar field as stripped text, empty when the record does not carry one."""
    value = reference.fields.get(name)
    if value is None or isinstance(value, bool):
        return ""
    if isinstance(value, str | int | float):
        return str(value).strip()
    return ""


def _export_names(value: Any) -> list[str]:
    """CSL name objects as the ``"Family, Given"`` strings the importer reads.

    A family name without a given name keeps its comma, so it comes back as a family name
    rather than turning into a literal; a corporate name is written as its literal text,
    which the importer keeps as a literal because it carries no comma.
    """
    if not isinstance(value, list):
        return []
    names: list[str] = []
    for name in value:
        if not isinstance(name, dict):
            continue
        family = str(name.get("family") or "").strip()
        given = str(name.get("given") or "").strip()
        if family:
            names.append(f"{family}, {given}" if given else f"{family},")
            continue
        literal = str(name.get("literal") or "").strip()
        if literal:
            names.append(literal)
    return names


def _export_date(reference: Reference) -> int | str | datetime.date | None:
    """``issued`` as a Hayagriva date at the precision the record has.

    A year-only date is an integer, a year and month an ``YYYY-MM`` string, and a full
    date a :class:`datetime.date`. All three are forms the importer reads back, so a
    round trip keeps the parts the record carried instead of inventing a month or a day.
    """
    issued = reference.fields.get("issued")
    if not isinstance(issued, dict):
        return None
    parts = issued.get("date-parts")
    if not isinstance(parts, list) or not parts or not isinstance(parts[0], list):
        return None
    values = [
        part
        for part in parts[0][:3]
        if isinstance(part, int) and not isinstance(part, bool) and part
    ]
    if not values:
        return None
    if len(values) == 1:
        return values[0]
    if len(values) == 3:
        try:
            return datetime.date(values[0], values[1], values[2])
        except ValueError:
            values = values[:2]
    return f"{values[0]:04d}-{values[1]:02d}"


def _serial_number(reference: Reference) -> dict[str, str] | str | None:
    """The record's identifiers under ``serial-number``, or a bare number.

    A number with no DOI, ISBN or ISSN is written as Hayagriva's scalar
    ``serial-number``, the shape the importer reads back into CSL ``number``.
    """
    parts = {
        hayagriva_name: value
        for csl_name, hayagriva_name in _SERIAL_NUMBERS
        if (value := _field_text(reference, csl_name))
    }
    if parts:
        return parts
    return _field_text(reference, "number") or None
