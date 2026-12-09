"""CSL-JSON and CSL YAML in and out, per the Citation Style Language data schema.

The library's own record format is CSL-JSON serialised as YAML, so both directions are
mostly a translation of the container: an item's fields are already the fields a record
holds. What is *not* a plain translation is the model's bookkeeping — aliases, attachments
and provenance live under ``custom.refman``, and the importers leave them behind, saying so
in the report. CSL YAML is the shape JabRef's YAML layout writes; it lives in
:mod:`pyrefman_csl.csl_yaml` because it shares the ``.yaml`` suffix with Hayagriva.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from pyrefman.core.importing import ImportedEntry
from pyrefman.core.model import Reference
from pyrefman.core.payload import split_custom

from .csl_yaml import CslYamlExporter, CslYamlImporter

__all__ = [
    "CslJsonExporter",
    "CslJsonImporter",
    "CslYamlExporter",
    "CslYamlImporter",
    "entries_from_text",
]

#: Keys an item carries that are not CSL fields: the model owns them or the schema does.
_NOT_FIELDS = frozenset({"id", "type", "citation-key", "custom"})

#: Where an item's key may hide, best first. The first is CSL's own.
_KEY_FIELDS = ("citation-key", "citation-key-short")

_SPACES = re.compile(r"\s+")


class CslJsonImporter:
    """Reads a CSL-JSON file: an array of items, or an object wrapping one.

    Parameters
    ----------
    None

    Attributes
    ----------
    name : str
        ``"csl-json"``, recorded as the provenance source of every field it produces.
    extensions : tuple of str
        ``(".json",)``.
    """

    name = "csl-json"
    extensions: tuple[str, ...] = (".json",)

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        """Read one CSL-JSON file.

        Parameters
        ----------
        path : pathlib.Path
            The file to read. Opened read-only, as UTF-8 with an optional byte-order mark.

        Returns
        -------
        entries : list of ImportedEntry
            One per usable item, in file order. An item without a ``type`` is skipped:
            the schema requires it, and a record without one cannot be filed.
        warnings : list of str
            What was skipped and why. Empty when every item became an entry.

        Notes
        -----
        Accepted shapes: a bare array of items, an object whose ``items`` member is that
        array, and a single item object. Nothing raises — an unreadable file is one
        report line, the same as any other importer.
        """
        try:
            text = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as error:
            return [], [f"{path.name}: unreadable file ({error})"]
        entries, warnings = entries_from_text(text)
        # A report line has to say which file it came from; in a directory import the
        # text function alone cannot know.
        return entries, [f"{path.name}: {warning}" for warning in warnings]


def entries_from_text(text: str) -> tuple[list[ImportedEntry], list[str]]:
    """Parse CSL-JSON that is already text — from a file, or from a response body.

    Parameters
    ----------
    text : str
        The whole document, already decoded.

    Returns
    -------
    entries : list of ImportedEntry
        One per usable item, in document order.
    warnings : list of str
        What was skipped and why.
    """
    try:
        document = json.loads(text)
    except json.JSONDecodeError as error:
        return [], [f"not JSON ({error.msg} at line {error.lineno})"]

    items, shape_warning = _items_of(document)
    if shape_warning is not None:
        return [], [shape_warning]

    entries: list[ImportedEntry] = []
    warnings: list[str] = []
    for position, item in enumerate(items, start=1):
        entry, notes = _entry_of(item, position)
        warnings.extend(notes)
        if entry is not None:
            entries.append(entry)
    return entries, warnings


def _items_of(document: Any) -> tuple[list[Any], str | None]:
    """The items in whatever shape the file used, or a sentence saying why there are none."""
    if isinstance(document, list):
        return document, None
    if isinstance(document, dict):
        wrapped = document.get("items")
        if isinstance(wrapped, list):
            return wrapped, None
        if "type" in document:
            return [document], None
        return [], "no items: expected an array, or an object with an 'items' array"
    return [], f"no items: expected an array of items, found {type(document).__name__}"


def _entry_of(item: Any, position: int) -> tuple[ImportedEntry | None, list[str]]:
    """One item as an entry, with the reason when it cannot become one."""
    if not isinstance(item, dict):
        return None, [f"item {position}: not an object, skipped"]

    item_type = item.get("type")
    if not isinstance(item_type, str) or not item_type.strip():
        return None, [f"item {position}: no type, skipped — the schema requires one"]

    key = ""
    for name in _KEY_FIELDS:
        value = item.get(name)
        if isinstance(value, str) and value.strip():
            key = _SPACES.sub("-", value.strip())
            break

    fields = {name: value for name, value in item.items() if name not in _NOT_FIELDS}
    notes: list[str] = []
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
            source="csl-json",
            custom=extras,
            foreign_custom=foreign,
        ),
        notes,
    )


class CslJsonExporter:
    """Writes references as a CSL-JSON array, the shape the schema and every CSL tool expect.

    What goes out is the record as it is stored: CSL fields, ``id``, ``type``,
    ``citation-key``, and the model's own ``custom.refman`` block. Collections are the one
    exception: a place in this library is not a fact about the work, CSL has no field for
    it, and it never leaves. A round trip through a CSL-JSON file therefore keeps the
    bibliographic data, and the importer says what it cannot bring back.

    Attributes
    ----------
    name : str
        ``"csl-json"``, the format name ``export_to`` asks for.
    extensions : tuple of str
        ``(".json",)``.
    """

    name = "csl-json"
    extensions: tuple[str, ...] = (".json",)

    def write(self, references: list[Reference], path: Path) -> Path:
        """Write references to a CSL-JSON file.

        Parameters
        ----------
        references : list of Reference
            The records to write, in the order given.
        path : pathlib.Path
            The file to write. Overwritten if it exists; UTF-8, two-space indent, one
            trailing newline.

        Returns
        -------
        pathlib.Path
            The file that was written, so a caller can chain or assert on it.
        """
        document = [_item_of(reference) for reference in references]
        path.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return path


def _item_of(reference: Reference) -> dict[str, Any]:
    """One reference as a CSL item, without the places it is filed in.

    ``to_csl`` is the record format and carries the whole model block; a foreign format
    must not. Only ``collections`` is removed, because CSL has no field for a place in
    this library and a reader would have no way to tell it from metadata.
    """
    item = reference.to_csl()
    refman = item.get("custom", {}).get("refman")
    if isinstance(refman, dict):
        refman.pop("collections", None)
    return item
