"""CSL YAML as JabRef's layout writes it, and the same items written back.

Both dialects under ``.yaml`` cannot be told apart by suffix, so the file's content decides:
a CSL YAML file opens with the ``references:`` root (possibly behind comments, blank lines
and a ``---`` marker), while a Hayagriva file opens with a citation key or a ``type:``
mapping. This importer claims the former by signature, leaves the latter to the Hayagriva
plugin and, when neither shape fits, says so in the report instead of raising.

JabRef's layout is not quite the CSL-JSON schema: it writes dates as scalars and names
``doi`` and ``url`` in lower case. The importer reads both spellings and both date shapes;
the exporter keeps the layout's field names and scalar dates, and writes real CSL name
objects instead of JabRef's literal-only names; this is the one deliberate divergence,
noted in the README.
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from pyrefman.core.encoding import read_text
from pyrefman.core.importing import ImportedEntry
from pyrefman.core.model import MODEL_OWNED, Reference
from pyrefman.core.payload import split_custom
from pyrefman.core.selection import Signature

#: Keys an item carries that are not CSL fields: the model owns them or the schema does.
_NOT_FIELDS = frozenset({"id", "type", "citation-key", "custom"})

#: Where an item's key may hide, best first: the schema's own name, then the layout's.
_KEY_FIELDS = ("citation-key", "id")

#: Fields whose value is a date. The schema wants date-parts; JabRef writes a scalar, and
#: the exporter follows the layout. The importer accepts both shapes.
_DATE_FIELDS = frozenset({"issued", "accessed", "event-date", "original-date", "submitted"})

#: The layout's lower-case spellings, back to the schema's names.
_LAYOUT_FIELDS = {"doi": "DOI", "url": "URL"}

#: The schema's names, out to the layout's lower-case spellings.
_FIELD_TO_LAYOUT = {schema: layout for layout, schema in _LAYOUT_FIELDS.items()}

#: Names that carry a person or an organisation, in the schema's list-of-objects shape.
_NAME_FIELDS = frozenset({"author", "editor", "translator", "container-author", "director"})

_SPACES = re.compile(r"\s+")

#: Blank lines and full-line comments, as YAML allows before a root or a document marker.
_LEADING = r"(?:[ \t]*(?:#[^\r\n]*)?\r?\n)*"

#: A CSL YAML file starts with the ``references:`` root, behind optional comments, blank
#: lines and a ``---`` marker. The marker may itself sit behind comments and blank lines.
_CSL_YAML = (
    r"^"
    + _LEADING
    + r"(?:---[ \t]*\r?\n"
    + _LEADING
    + r")?"
    + r"[ \t]*references:[ \t]*(?:\[\])?[ \t]*(?:\r?\n|$)"
)

#: A Hayagriva entry: a column-zero key whose mapping carries an indented ``type:``.
_HAYAGRIVA_ENTRY = re.compile(r"(?m)^[A-Za-z0-9_.\"'-]+:\s*\r?\n[ \t]+type:\s*\S+")

#: A Hayagriva single entry, unwrapped: a top-level ``type:`` line.
_HAYAGRIVA_TYPED = re.compile(r"(?m)^type:\s*[A-Za-z][\w-]*\s*$")

#: The first meaningful line of a YAML mapping: ``key:`` or ``key: value``, after the
#: comments, blank lines and optional ``---`` marker that may precede it.
_YAML_MAPPING = re.compile(
    r"^"
    + _LEADING  # blank and comment lines before the marker
    + r"(?:---[ \t]*\r?\n)?"  # optional document marker
    + _LEADING  # blank and comment lines between the marker and the first key
    + r"[ \t]*[^\s#\-][^:\r\n]*:(?:[ \t]+[^\r\n]+|[ \t]*)(?:\r?\n|$)"
)


class CslYamlImporter:
    """Reads a ``references:`` root of CSL items, as JabRef's YAML layout writes it.

    Both spellings of a date are accepted (JabRef's scalar ``2020-10-14`` and the schema's
    ``date-parts``), and so are both name spellings: a literal-only name object and a full
    CSL name. A file that is Hayagriva rather than CSL YAML is named in the
    report and produces no records, because the two formats share the suffix.

    Parameters
    ----------
    None

    Attributes
    ----------
    name : str
        ``"csl-yaml"``, recorded as the provenance origin of every field it produces.
    extensions : tuple of str
        ``(".yaml",)``.
    signatures : tuple of Signature
        One anchored regex for the ``references:`` root after optional comments, blank
        lines and a ``---`` marker.
    priority : int
        ``0``; Hayagriva declares the lower one, because its signature is the more
        specific claim on the file.
    """

    name = "csl-yaml"
    extensions: tuple[str, ...] = (".yaml",)
    signatures: tuple[Signature, ...] = (Signature(kind="regex", value=_CSL_YAML),)
    priority = 0

    def sniff(self, head: str) -> bool:
        """Answer whether the decoded head opens like a YAML mapping.

        The fallback exists for a ``.yaml`` that is neither dialect: without it, selection
        would raise for a file both plugins claim, instead of this importer reporting what
        it found. It is only asked when no signature matched, so a Hayagriva signature
        always decides its own file first.

        Parameters
        ----------
        head : str
            The decoded head of the file, at most
            :data:`pyrefman.core.encoding.HEAD_BYTES`.

        Returns
        -------
        bool
            ``True`` for a document whose first meaningful line is a ``key:`` mapping
            entry, after optional comments, blank lines and a ``---`` marker. ``False``
            for an empty head, a sequence, or anything that does not look like YAML.
        """
        return _YAML_MAPPING.match(head) is not None

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        """Read one CSL YAML file.

        Parameters
        ----------
        path : pathlib.Path
            The file to read. It is decoded by
            :func:`pyrefman.core.encoding.read_text`, so UTF-16, Windows-1252 and a
            byte-order mark are read the way every other importer reads them.

        Returns
        -------
        entries : list of ImportedEntry
            One per usable item under ``references``, in file order. An item without a
            ``type`` is skipped: the schema requires it.
        warnings : list of str
            What was skipped and why, with the file name. A Hayagriva file is named as
            such; a file that is neither dialect names both instead of raising.

        Notes
        -----
        Nothing raises for the content: an unreadable or malformed file is one report
        line. A record's model-owned keys under ``custom.refman`` are not taken from the
        file and are reported, exactly as the CSL-JSON importer does.
        """
        try:
            text = read_text(path)
        except OSError as error:
            return [], [f"{path.name}: unreadable file ({error})"]

        try:
            document = yaml.safe_load(text)
        except yaml.YAMLError as error:
            return [], [_other_dialect(text, path.name, f"not YAML ({error})")]

        if not isinstance(document, dict):
            return [], [_other_dialect(text, path.name, _shape_of(document))]
        if "references" not in document:
            return [], [_other_dialect(text, path.name, "no 'references' root")]

        items = document["references"]
        if not isinstance(items, list):
            return [], [f"{path.name}: 'references' is not a list of items"]

        entries: list[ImportedEntry] = []
        warnings: list[str] = []
        for position, item in enumerate(items, start=1):
            entry, notes = _entry_of(item, position)
            warnings.extend(f"{path.name}: {note}" for note in notes)
            if entry is not None:
                entries.append(entry)
        return entries, warnings


def _entry_of(item: Any, position: int) -> tuple[ImportedEntry | None, list[str]]:
    """One item under ``references`` as an entry, with the reason when it cannot be one."""
    if not isinstance(item, dict):
        return None, [f"item {position}: not a mapping, skipped"]

    item_type = item.get("type")
    if not isinstance(item_type, str) or not item_type.strip():
        return None, [f"item {position}: no type, skipped (the schema requires one)"]

    key = ""
    for name in _KEY_FIELDS:
        value = item.get(name)
        if isinstance(value, str | int) and str(value).strip():
            key = _SPACES.sub("-", str(value).strip())
            break

    notes: list[str] = []
    fields = _fields_of(item, key or f"item {position}", notes)

    extras: dict[str, Any] = {}
    foreign: dict[str, Any] = {}
    custom = item.get("custom")
    if isinstance(custom, dict) and custom:
        extras, foreign, ignored = split_custom(custom)
        if ignored:
            notes.append(
                f"{key or f'item {position}'}: {', '.join(ignored)} belong to the model "
                "and were not taken from the file"
            )

    return (
        ImportedEntry(
            key=key,
            type=item_type.strip(),
            fields=fields,
            origin="csl-yaml",
            custom=extras,
            foreign_custom=foreign,
        ),
        notes,
    )


def _fields_of(item: dict[str, Any], where: str, notes: list[str]) -> dict[str, Any]:
    """The item's CSL fields, with the layout's spellings and shapes brought into line."""
    fields: dict[str, Any] = {
        name: value for name, value in item.items() if name not in _NOT_FIELDS
    }
    # The layout's lower-case spelling fills in only where the schema's name is absent,
    # so a file carrying both cannot shadow the schema's field.
    for layout_name, schema_name in _LAYOUT_FIELDS.items():
        if layout_name in item and schema_name not in fields:
            fields[schema_name] = item[layout_name]
        fields.pop(layout_name, None)

    for name in _DATE_FIELDS & fields.keys():
        converted = _date_of(fields[name])
        if converted is None:
            notes.append(f"{where}: {name} is not a date, left out")
            del fields[name]
        else:
            fields[name] = converted

    for name in _NAME_FIELDS & fields.keys():
        fields[name] = _names_of(fields[name])
    return fields


def _date_of(value: Any) -> dict[str, Any] | None:
    """Turn a scalar date or a ``date-parts`` mapping into the schema's shape."""
    if isinstance(value, dict):
        parts = value.get("date-parts")
        if not isinstance(parts, list):
            return None
        rows: list[list[int]] = []
        for row in parts:
            row_parts = _date_parts(row)
            if row_parts:
                rows.append(row_parts)
        return {"date-parts": rows}
    if isinstance(value, date):
        return {"date-parts": [[value.year, value.month, value.day]]}
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return {"date-parts": [[value]]} if value else None
    if isinstance(value, str):
        parts = _date_parts(value)
        return {"date-parts": [parts]} if parts else None
    return None


def _date_parts(value: Any) -> list[int]:
    """The integer parts of one date row, empty when it holds no number."""
    if isinstance(value, list):
        parts = [part for part in (int(part) for part in value if _is_number(part)) if part]
        return parts[:3]
    if isinstance(value, str):
        pieces = re.split(r"[-/.]", value.strip())
        return [int(piece) for piece in pieces if piece.isdigit() and int(piece)][:3]
    if isinstance(value, int) and not isinstance(value, bool):
        return [value]
    return []


def _is_number(value: Any) -> bool:
    """Whether a date-part value can be read as an integer."""
    return isinstance(value, int) and not isinstance(value, bool)


def _names_of(value: Any) -> list[dict[str, Any]]:
    """The schema's list of name objects, accepting JabRef's literal-only spelling."""
    if isinstance(value, str):
        return [{"literal": value}] if value.strip() else []
    if not isinstance(value, list):
        return []
    names: list[dict[str, Any]] = []
    for name in value:
        if isinstance(name, dict):
            names.append(name)
        elif isinstance(name, str) and name.strip():
            names.append({"literal": name})
    return names


def _other_dialect(text: str, filename: str, reason: str) -> str:
    """Name the dialect a non-CSL-YAML file looks like, or say it is neither."""
    if _hayagriva_shaped(text) or _HAYAGRIVA_ENTRY.search(text) or _HAYAGRIVA_TYPED.search(text):
        return (
            f"{filename}: looks like Hayagriva YAML, not CSL YAML ({reason}); "
            "the Hayagriva importer reads that format"
        )
    return f"{filename}: neither CSL YAML (a 'references:' root) nor Hayagriva YAML ({reason})"


def _hayagriva_shaped(text: str) -> bool:
    """Whether the document parses as a Hayagriva entry, without parsing Hayagriva."""
    try:
        document = yaml.safe_load(text)
    except yaml.YAMLError:
        return False
    if not isinstance(document, dict):
        return False
    if isinstance(document.get("type"), str):
        return True
    return any(isinstance(value, dict) and "type" in value for value in document.values())


def _shape_of(document: Any) -> str:
    """A short phrase for what the YAML held instead of a mapping."""
    if document is None:
        return "empty document"
    if isinstance(document, list):
        return "a YAML sequence, not a mapping"
    return f"a YAML {type(document).__name__}, not a mapping"


class CslYamlExporter:
    """Writes references under a ``references:`` root, the layout JabRef's YAML tooling reads.

    Each record becomes one CSL item whose ``id`` is the citation key. Field names follow
    the layout, so ``DOI`` and ``URL`` are written as ``doi`` and ``url``; everything else
    keeps its schema name. Names stay real CSL name objects rather than JabRef's
    literal-only form, the one deliberate divergence. Dates follow JabRef's scalar shape
    at the record's precision, and the importer reads both that and CSL ``date-parts``, so
    a round trip keeps the parts the record carried.

    The model's bookkeeping (``aliases``, ``attachments``, ``provenance``) is not written:
    it describes this library, not the work, and a file may not set it on import. Our own
    extra slots and other tools' ``custom`` keys are kept.

    Parameters
    ----------
    None

    Attributes
    ----------
    name : str
        ``"csl-yaml"``, the format name ``export_to`` asks for.
    extensions : tuple of str
        ``(".yaml",)``.
    """

    name = "csl-yaml"
    extensions: tuple[str, ...] = (".yaml",)

    def write(self, references: list[Reference], path: Path) -> Path:
        """Write references to a CSL YAML file.

        Parameters
        ----------
        references : list of Reference
            The records to write, in the order given.
        path : pathlib.Path
            The file to write. Overwritten if it exists; UTF-8, with the ``---`` document
            marker JabRef's begin layout writes.

        Returns
        -------
        pathlib.Path
            The file that was written, so a caller can chain or assert on it.
        """
        document = {"references": [_item_of(reference) for reference in references]}
        text = yaml.safe_dump(
            document,
            allow_unicode=True,
            default_flow_style=False,
            explicit_start=True,
            sort_keys=False,
            width=4096,
        )
        path.write_text(text, encoding="utf-8")
        return path


def _item_of(reference: Reference) -> dict[str, Any]:
    """One reference as the layout's item: identity, fields, then what survives of custom."""
    item: dict[str, Any] = {"id": reference.citation_key, "type": reference.type}
    item.update(
        {
            _FIELD_TO_LAYOUT.get(name, name): (
                _scalar_date(value) if name in _DATE_FIELDS else value
            )
            for name, value in reference.fields.items()
        }
    )
    custom = dict(reference.foreign_custom)
    ours = {
        name: value for name, value in reference.refman_extra.items() if name not in MODEL_OWNED
    }
    if ours:
        custom["refman"] = ours
    if custom:
        item["custom"] = custom
    return item


def _scalar_date(value: Any) -> Any:
    """A CSL ``date-parts`` field as JabRef's scalar, at the record's precision.

    A year-only date is an integer, a year and month an ``YYYY-MM`` string, and a full
    date a :class:`datetime.date`, so PyYAML emits it unquoted (``2020-10-14``). A value
    that is not ``date-parts`` is left as it came, so a malformed field is not discarded.
    """
    if not isinstance(value, dict):
        return value
    parts = value.get("date-parts")
    if not isinstance(parts, list) or not parts or not isinstance(parts[0], list):
        return value
    numbers = [
        part
        for part in parts[0][:3]
        if isinstance(part, int) and not isinstance(part, bool) and part
    ]
    if not numbers:
        return value
    if len(numbers) == 1:
        return numbers[0]
    if len(numbers) >= 3:
        try:
            return date(numbers[0], numbers[1], numbers[2])
        except ValueError:
            numbers = numbers[:2]
    return f"{numbers[0]:04d}-{numbers[1]:02d}"
