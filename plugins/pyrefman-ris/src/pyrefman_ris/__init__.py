"""Reading RIS files, the format library catalogues and publisher sites export.

One ``TY  - `` … ``ER  - `` block becomes one record. Nothing raises for a bad block:
an unknown record type is imported as ``article`` with a report line, an unknown tag is
named in the report, and a block without a ``TY`` line costs only itself.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from pyrefman.core.encoding import read_text
from pyrefman.core.importing import ImportedEntry
from pyrefman.core.selection import Signature

from .tables import FALLBACK_TYPE, FIELD_TAGS, KNOWN_TAGS, TYPE_TO_CSL

#: A RIS line: a two-character tag, ``  - `` and the value. A missing trailing space is
#: common (``ER  -``), so the space after the dash is optional.
_TAG_LINE = re.compile(r"^([A-Z][A-Z0-9])  - ?(.*)$")

#: The framing tags; every other tag is data.
_FRAMING = frozenset({"TY", "ER"})


class RisImporter:
    """Reads a ``.ris`` file and hands the core CSL-shaped entries.

    The file is decoded by :func:`pyrefman.core.encoding.read_text`, so a UTF-8 file, one
    with a byte-order mark, a UTF-16 export and an old Windows-1252 export are read the
    way every other importer reads them.

    Attributes
    ----------
    name : str
        ``"ris"``, recorded as the provenance source of every field it produces.
    extensions : tuple of str
        ``(".ris",)``.
    signatures : tuple of Signature
        One line-start regex on the ``TY`` tag, so a file is claimed by its content and
        not by registration order.
    priority : int
        ``0``. No second RIS dialect is known, so there is nothing to outrank.
    """

    name = "ris"
    extensions: tuple[str, ...] = (".ris",)
    signatures: tuple[Signature, ...] = (Signature(kind="regex", value=r"(?m)^TY  - "),)
    priority = 0

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        """Read one ``.ris`` file.

        Parameters
        ----------
        path : pathlib.Path
            The file to read. Opened read-only, in whatever encoding it carries.

        Returns
        -------
        entries : list of ImportedEntry
            One per usable RIS block, in file order.
        warnings : list of str
            One line per block that was skipped or had to be guessed, prefixed with the
            file name so a directory import says which file it came from.
        """
        try:
            text = read_text(path)
        except OSError as error:
            return [], [f"{path.name}: unreadable file ({error})"]
        entries, warnings = entries_from_text(text)
        return entries, [f"{path.name}: {warning}" for warning in warnings]


def entries_from_text(text: str) -> tuple[list[ImportedEntry], list[str]]:
    """Parse RIS that is already text — from a file, or from a response body.

    Parameters
    ----------
    text : str
        The whole document, already decoded.

    Returns
    -------
    entries : list of ImportedEntry
        One per usable block, in document order. ``key`` is empty: RIS has no citation
        key, and the manager derives one.
    warnings : list of str
        What was skipped or guessed, by block number. Empty when every block was
        understood.
    """
    entries: list[ImportedEntry] = []
    warnings: list[str] = []
    for position, block in enumerate(_blocks(_logical_lines(text)), start=1):
        entry, notes = _entry_of(block, position)
        warnings.extend(notes)
        if entry is not None:
            entries.append(entry)
    return entries, warnings


def _logical_lines(text: str) -> list[list[str]]:
    """Split the file into ``[tag, value]`` pairs, folding wrapped lines into the tag above.

    RIS has no quoting: a line that is not a tag line continues the value of the line
    before it, which is how catalogue exports wrap a long abstract.
    """
    lines: list[list[str]] = []
    for raw in text.splitlines():
        match = _TAG_LINE.match(raw)
        if match is not None:
            lines.append([match.group(1), match.group(2).strip()])
        elif raw.strip() and lines:
            lines[-1][1] = f"{lines[-1][1]} {raw.strip()}".strip()
    return lines


def _blocks(lines: list[list[str]]) -> list[list[tuple[str, str]]]:
    """Group the logical lines into blocks, each starting at a ``TY`` and ending at ``ER``.

    A ``TY`` closes the block before it even without an ``ER``, and a file that runs out
    without one still yields its last block, so one truncated record does not swallow
    the next.
    """
    blocks: list[list[tuple[str, str]]] = []
    current: list[tuple[str, str]] = []
    for tag, value in lines:
        if tag == "TY" and current:
            blocks.append(current)
            current = [(tag, value)]
        elif tag == "ER":
            current.append((tag, value))
            blocks.append(current)
            current = []
        else:
            current.append((tag, value))
    if current:
        blocks.append(current)
    return blocks


def _entry_of(
    block: list[tuple[str, str]], position: int
) -> tuple[ImportedEntry | None, list[str]]:
    """One block as an entry, or the reason it cannot become one."""
    record_type = next((value for tag, value in block if tag == "TY"), None)
    if record_type is None:
        return None, [f"block {position}: no TY  - line; skipped"]

    values: dict[str, list[str]] = {}
    for tag, value in block:
        if tag not in _FRAMING:
            values.setdefault(tag, []).append(value)

    notes: list[str] = []
    csl_type = TYPE_TO_CSL.get(record_type.strip().upper())
    if csl_type is None:
        csl_type = FALLBACK_TYPE
        notes.append(
            f"block {position}: unknown RIS type {record_type!r}; imported as {FALLBACK_TYPE}"
        )

    unknown = sorted(set(values) - KNOWN_TAGS)
    if unknown:
        notes.append(f"block {position}: unknown RIS tag(s): {', '.join(unknown)}")

    return (
        ImportedEntry(key="", type=csl_type, fields=_fields_of(values)),
        notes,
    )


def _fields_of(values: dict[str, list[str]]) -> dict[str, Any]:
    """The CSL fields a block's tags describe."""
    fields: dict[str, Any] = {}

    for role in ("author", "editor"):
        names = [_name(value) for value in _all(values, FIELD_TAGS[role]) if value]
        if names:
            fields[role] = names

    for field in (
        "title",
        "container-title",
        "collection-title",
        "publisher",
        "publisher-place",
        "volume",
        "issue",
        "DOI",
        "URL",
        "abstract",
    ):
        text = _first(values, FIELD_TAGS[field])
        if text:
            fields[field] = text

    page = _page(values)
    if page:
        fields["page"] = page

    issued = _issued(values)
    if issued:
        fields["issued"] = issued

    keywords = [value for value in _all(values, FIELD_TAGS["keyword"]) if value]
    if keywords:
        fields["keyword"] = ", ".join(keywords)

    notes = [value for value in _all(values, FIELD_TAGS["note"]) if value]
    if notes:
        fields["note"] = "\n".join(notes)

    return fields


def _all(values: dict[str, list[str]], tags: tuple[str, ...]) -> list[str]:
    """Every value a block has under any of these tags, in tag then file order."""
    return [value for tag in tags for value in values.get(tag, [])]


def _first(values: dict[str, list[str]], tags: tuple[str, ...]) -> str:
    """The first non-empty value under the best tag the block has."""
    return next((value for value in _all(values, tags) if value), "")


def _name(value: str) -> dict[str, str]:
    """One RIS author line as a CSL name object.

    ``Family, Given`` becomes a two-part name; a line without a comma is taken as a
    literal, the shape CSL uses for a corporate author or a mononym.
    """
    family, comma, given = value.partition(",")
    if not comma:
        return {"literal": value.strip()}
    name = {"family": family.strip()}
    if given.strip():
        name["given"] = given.strip()
    return name


def _page(values: dict[str, list[str]]) -> str:
    """``SP`` and ``EP`` as one CSL page string, ``"2309-2327"``."""
    start = _first(values, ("SP",))
    end = _first(values, ("EP",))
    if start and end:
        return f"{start}-{end}"
    return start or end


def _issued(values: dict[str, list[str]]) -> dict[str, list[list[int]]] | None:
    """A RIS date as CSL ``issued``, skipping a ``Y1`` that does not parse.

    RIS writes ``YYYY``, ``YYYY/MM``, ``YYYY/MM/DD`` and pads missing parts with ``0`` or
    nothing: ``2020///`` is a year, ``2020/05/01/`` a full date. A date without a
    four-digit year is left out rather than guessed.
    """
    for tag in FIELD_TAGS["issued"]:
        for value in values.get(tag, []):
            parts = _date_parts(value)
            if parts is not None:
                return {"date-parts": [parts]}
    return None


def _date_parts(value: str) -> list[int] | None:
    """``2020/05/01/`` as ``[2020, 5, 1]``, or ``None`` when there is no year to read."""
    pieces = value.strip().split("/")
    year = pieces[0].strip()
    if len(year) != 4 or not year.isdigit():
        return None
    parts = [int(year)]
    for piece, limit in zip(pieces[1:3], (12, 31), strict=False):
        number = piece.strip()
        if not number.isdigit() or not 1 <= int(number) <= limit:
            break
        parts.append(int(number))
    return parts
