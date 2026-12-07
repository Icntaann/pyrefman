"""Reading the tagged half of an EndNote export: percent-tagged lines.

Older EndNote setups export ``%0 Book`` followed by one ``%A``/``%T``/... line per field.
There is no blank-line separator in the files people actually have: a new ``%0`` starts
the next record, a field runs to the next tag line, and the last line may have no newline.
"""

from __future__ import annotations

import re
from typing import Any

from pyrefman.core.importing import ImportedEntry

from .names import csl_name

#: A tag line: ``%`` and one non-space code, then the value after one space.
_TAG_LINE = re.compile(r"^%(\S)(?:[ \t](.*))?$")

#: A four-digit year, wherever it sits in the date field.
_YEAR = re.compile(r"(?<!\d)(\d{4})(?!\d)")

#: ``%0`` values, lower-cased, onto the CSL item type they mean.
_TYPE_NAMES = {
    "artwork": "graphic",
    "book": "book",
    "book section": "chapter",
    "conference": "paper-conference",
    "conference paper": "paper-conference",
    "conference proceedings": "paper-conference",
    "dataset": "dataset",
    "edited book": "book",
    "electronic article": "article-journal",
    "electronic book": "book",
    "electronic book section": "chapter",
    "film or broadcast": "motion_picture",
    "generic": "article",
    "journal": "article-journal",
    "journal article": "article-journal",
    "magazine article": "article-magazine",
    "manuscript": "manuscript",
    "map": "map",
    "newspaper article": "article-newspaper",
    "patent": "patent",
    "personal communication": "personal_communication",
    "report": "report",
    "review": "article-journal",
    "thesis": "thesis",
    "unpublished work": "manuscript",
    "web page": "webpage",
}

#: ``%A`` is repeatable; every other tag fills one CSL slot.
_SINGLE_FIELDS = {
    "T": "title",
    "J": "container-title",
    "V": "volume",
    "N": "issue",
    "P": "page",
    "U": "URL",
    "X": "abstract",
    "I": "publisher",
    "C": "publisher-place",
}

#: Every tag the reader maps. Anything else is named once per file.
_KNOWN_TAGS = frozenset(_SINGLE_FIELDS) | frozenset({"0", "A", "D", "K", "R"})


def read_tagged(text: str) -> tuple[list[ImportedEntry], list[str]]:
    """Read the records of an EndNote tagged-text export.

    Parameters
    ----------
    text : str
        The whole file, already decoded.

    Returns
    -------
    entries : list of ImportedEntry
        One per ``%0`` record that carries a title and at least one further tag, in file
        order. A record without a title is skipped like one in the XML reader.
    warnings : list of str
        Records without ``%0``, records that carry no field beside it, records without a
        title, unknown record types, and one line naming every tag outside the mapped
        set; each is keyed by record position, because the text carries no file name.
    """
    records = _records(text)
    entries: list[ImportedEntry] = []
    warnings: list[str] = []
    unmapped: set[str] = set()
    for position, record in enumerate(records, start=1):
        where = f"record {position}"
        if "0" not in record:
            warnings.append(f"{where}: no %0 record type; skipped")
            continue
        if set(record) <= {"0"}:
            warnings.append(f"{where}: no fields; skipped")
            continue
        unmapped |= set(record) - _KNOWN_TAGS
        entry, notes = _entry(record, where)
        warnings.extend(notes)
        if entry is not None:
            entries.append(entry)
    if unmapped:
        warnings.append(
            f"unmapped EndNote tag(s) not imported: "
            f"{', '.join('%' + tag for tag in sorted(unmapped))}"
        )
    return entries, warnings


def _records(text: str) -> list[dict[str, list[str]]]:
    """Split the file at ``%0`` lines and group every field's values by its tag.

    A line that is not a tag line continues the field above it, so a value wrapped over
    several lines survives as one value: the break is a soft wrap, not a paragraph, and
    joining with a space keeps a name or a title readable. A blank line between records is
    ignored: the next ``%0`` is the separator, not the blank line.
    """
    records: list[dict[str, list[str]]] = []
    current: dict[str, list[str]] = {}
    last_tag = ""
    for raw in text.splitlines():
        match = _TAG_LINE.match(raw)
        if match is None:
            if raw.strip() and current and last_tag:
                current[last_tag][-1] = f"{current[last_tag][-1]} {raw.strip()}".strip()
            continue
        tag, value = match.group(1), (match.group(2) or "").strip()
        if tag == "0":
            if current:
                records.append(current)
            current = {"0": [value]}
            last_tag = tag
            continue
        if not current:
            current = {}
        current.setdefault(tag, []).append(value)
        last_tag = tag
    if current:
        records.append(current)
    return records


def _entry(record: dict[str, list[str]], where: str) -> tuple[ImportedEntry | None, list[str]]:
    """One ``%0`` record as an entry, or the reason it cannot become one."""
    fields: dict[str, Any] = {}
    authors = [name for name in map(csl_name, record.get("A", [])) if name]
    if authors:
        fields["author"] = authors
    for tag, name in _SINGLE_FIELDS.items():
        value = _first(record.get(tag, [])) if tag == "J" else _last(record.get(tag, []))
        if value:
            fields[name] = value
    keywords = [value for value in record.get("K", []) if value]
    if keywords:
        fields["keyword"] = ", ".join(keywords)
    doi = _last(record.get("R", []))
    if doi.startswith("doi:"):
        doi = doi[4:].strip()
    if doi:
        fields["DOI"] = doi

    custom: dict[str, str] = {}
    date = _last(record.get("D", []))
    year = _YEAR.search(date)
    if year is not None:
        fields["issued"] = {"date-parts": [[int(year.group(1))]]}
    if date:
        custom["date"] = date

    raw_type = _last(record["0"])
    csl_type, notes = _type_of(raw_type, where)
    if not fields.get("title"):
        notes.append(f"{where}: no title; skipped")
        return None, notes
    return ImportedEntry(key="", type=csl_type, fields=fields, custom=custom), notes


def _type_of(name: str, where: str) -> tuple[str, list[str]]:
    """The CSL type a ``%0`` value names, falling back to ``article``."""
    csl_type = _TYPE_NAMES.get(" ".join(name.lower().split()))
    if csl_type is not None:
        return csl_type, []
    if not name:
        return "article", []
    return "article", [f"{where}: unknown record type {name!r}; imported as article"]


def _last(values: list[str]) -> str:
    """The last non-empty value, which is the one a repeated tag leaves behind."""
    for value in reversed(values):
        if value:
            return value
    return ""


def _first(values: list[str]) -> str:
    """The first non-empty value, for a tag whose repeat means an alternate form."""
    for value in values:
        if value:
            return value
    return ""
