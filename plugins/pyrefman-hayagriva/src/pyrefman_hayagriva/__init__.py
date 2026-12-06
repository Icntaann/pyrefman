"""Hayagriva bibliography files in, for Typst documents.

Hayagriva is the bibliography format Typst reads: a YAML mapping from citation key to an
entry, whose ``type`` names the kind of work and whose ``parent`` describes the journal,
book or repository the work sits in. This plugin maps that dialect onto CSL and stops; an
exporter is a separate ticket.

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
from pyrefman.core.selection import Signature

__all__ = ["HayagrivaImporter"]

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

#: A CSL YAML root behind optional comments, the other dialect. A leading ``---`` is left out
#: deliberately: the CSL YAML importer's signature or sniff handles every spelling of it, and a
#: root it misses reaches this plugin's sniff so the file is reported instead of raised over.
_CSL_ROOT = re.compile(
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
            comments — the CSL YAML importer's own sniff covers that one. ``True``
            otherwise, so the file reaches :meth:`load` and is named there.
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
