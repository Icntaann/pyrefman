"""The shared tagged-text parser: one record splitter, one dialect at a time.

A tagged export is a run of ``TAG value`` lines, a record header, continuation lines and a
blank line or end tag between records. That shape is the same for ISI, RefWorks, Refer and
Ovid; only the tag names and boundaries differ. This module owns the shape; a
:class:`~pyrefman_tagged.dialect.Dialect` owns the names.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from pyrefman.core.encoding import read_text
from pyrefman.core.importing import ImportedEntry

from .dialect import Dialect
from .names import authors_of

#: A four-digit year, wherever it sits in a date value.
_YEAR = re.compile(r"(?<!\d)(\d{4})(?!\d)")

#: A month name or abbreviation onto its number.
_MONTHS = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}

#: A DOI inside a larger value, such as ISI's ``ID`` field.
_DOI_IN_TEXT = re.compile(r"10\.\d{4,9}/[^\s\[\],;]+")

#: Runs of whitespace, collapsed when a value is unfolded.
_SPACES = re.compile(r"\s+")

#: The separator between two keywords in one value.
_KEYWORD_SEPARATOR = re.compile(r"\s*;\s*")

#: Date tokens, split at every separator an export uses between month, day and year.
_DATE_SEPARATOR = re.compile(r"[\s,\-/]+")


def read_tagged(text: str, dialect: Dialect) -> tuple[list[ImportedEntry], list[str]]:
    """Read every record a tagged-text document contains.

    Parameters
    ----------
    text : str
        The whole document, already decoded.
    dialect : Dialect
        How the format spells its tags and where a record starts and ends.

    Returns
    -------
    entries : list of ImportedEntry
        One per record that carries a title, in document order. ``key`` is empty because
        none of these formats writes a citation key; the manager derives one.
    warnings : list of str
        Records without a title, and the tags outside the dialect's table named once for
        the file. Empty when every record was understood and every tag mapped.
    """
    records = _records(text, dialect)
    if not records:
        return [], [f"no {dialect.name.upper()} records found"]
    entries: list[ImportedEntry] = []
    warnings: list[str] = []
    unmapped: set[str] = set()
    known = _known_tags(dialect)
    for position, record in enumerate(records, start=1):
        unmapped |= set(record) - known
        entry, notes = _entry(record, position, dialect)
        warnings.extend(notes)
        if entry is not None:
            entries.append(entry)
    if unmapped:
        warnings.append(
            f"unmapped {dialect.name.upper()} tag(s) not imported: {', '.join(sorted(unmapped))}"
        )
    return entries, warnings


def load_tagged(
    path: Path,
    parse: Callable[[str], tuple[list[ImportedEntry], list[str]]],
) -> tuple[list[ImportedEntry], list[str]]:
    """Read one tagged file and prefix its report lines with the file name.

    Every dialect's ``load`` shares this policy: an unreadable or empty file is a report
    line, and a line the parser wrote without a file name gets one.

    Parameters
    ----------
    path : pathlib.Path
        The file to read, decoded by :func:`pyrefman.core.encoding.read_text`.
    parse : callable
        The dialect's text parser, such as :func:`read_tagged` bound to a dialect.

    Returns
    ----------
    entries : list of ImportedEntry
        What the parser produced, in file order.
    warnings : list of str
        What was skipped or left out, each prefixed with the file name.
    """
    try:
        text = read_text(path)
    except OSError as error:
        return [], [f"{path.name}: unreadable file ({error})"]
    if not text.strip():
        return [], [f"{path.name}: empty file"]
    entries, warnings = parse(text)
    return entries, [f"{path.name}: {warning}" for warning in warnings]


def _known_tags(dialect: Dialect) -> set[str]:
    """Every tag the dialect reads, plus its structural bookkeeping."""
    tags = set(dialect.fields)
    tags.update(dialect.author_tags)
    tags.update(dialect.editor_tags)
    tags.update(dialect.keyword_tags)
    tags.update(dialect.date_tags)
    tags.update(dialect.start_page_tags)
    tags.update(dialect.end_page_tags)
    tags.update(dialect.range_page_tags)
    tags.update(dialect.doi_tags)
    tags.update(dialect.doi_search_tags)
    tags.update(dialect.identifiers)
    tags.update(dialect.type_tags)
    tags.update(dialect.title_fallback_tags)
    tags.update(dialect.structural_tags)
    tags.add(dialect.title_tag)
    if dialect.record_start is not None:
        tags.add(dialect.record_start)
    if dialect.record_end is not None:
        tags.add(dialect.record_end)
    return tags


def _records(text: str, dialect: Dialect) -> list[dict[str, list[str]]]:
    """Split the document into records, keeping every line as one value part.

    A tag line opens a value; an indented line continues the field above it. The parts are
    left separate, because a continuation is a wrapped title in one field and a second
    author in another — the field's role, not the splitter, decides how to join them.
    """
    records: list[dict[str, list[str]]] = []
    current: dict[str, list[str]] = {}
    last_tag = ""
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line.strip():
            if dialect.blank_line_ends and current:
                records.append(current)
                current = {}
                last_tag = ""
            continue
        match = dialect.tag_line.match(line)
        if match is None:
            if line[:1].isspace() and current and last_tag:
                current[last_tag].append(line.strip())
            continue
        tag = match.group(1)
        value = (match.group(2) or "").strip()
        if tag == dialect.record_end:
            if current:
                current.setdefault(tag, []).append(value)
                records.append(current)
            current = {}
            last_tag = ""
            continue
        if tag == dialect.record_start and current:
            records.append(current)
            current = {}
        if dialect.record_start is not None and not current and tag != dialect.record_start:
            continue
        current.setdefault(tag, []).append(value)
        last_tag = tag
    if current:
        records.append(current)
    return records


def _entry(
    record: dict[str, list[str]], position: int, dialect: Dialect
) -> tuple[ImportedEntry | None, list[str]]:
    """One record as an entry, or the reason it cannot become one."""
    title = _title(record, dialect)
    if not title:
        return None, [f"record {position}: no title; skipped"]
    fields: dict[str, Any] = {}
    for tag, name in dialect.fields.items():
        value = _joined(record.get(tag, []))
        if value:
            fields[name] = value
    author_parts = [part for tag in dialect.author_tags for part in record.get(tag, [])]
    authors = authors_of(author_parts, dialect.author_separator)
    if authors:
        fields["author"] = authors
    editor_parts = [part for tag in dialect.editor_tags for part in record.get(tag, [])]
    editors = authors_of(editor_parts)
    if editors:
        fields["editor"] = editors
    keywords = _keywords(record, dialect)
    if keywords:
        fields["keyword"] = keywords
    page = _page(record, dialect)
    if page:
        fields["page"] = page
    doi = _doi(record, dialect)
    if doi:
        fields["DOI"] = doi
    issued, raw_date = _issued(record, dialect)
    if issued is not None:
        fields["issued"] = {"date-parts": [issued]}
    custom: dict[str, Any] = {}
    if raw_date:
        custom["date"] = raw_date
    identifiers = {
        scheme: value
        for tag, scheme in dialect.identifiers.items()
        if (value := _last(record.get(tag, [])))
    }
    if identifiers:
        custom["identifiers"] = identifiers
    item_type, type_notes = _item_type(record, position, dialect)
    return (
        ImportedEntry(
            key="",
            type=item_type,
            fields=fields,
            source=dialect.name,
            custom=custom,
        ),
        type_notes,
    )


def _joined(parts: list[str]) -> str:
    """The non-empty parts joined with one space, which unfolds a wrapped value."""
    return _SPACES.sub(" ", " ".join(part for part in parts if part)).strip()


def _title(record: dict[str, list[str]], dialect: Dialect) -> str:
    """The title from its own tag, else from the first fallback tag the record carries."""
    title = _joined(record.get(dialect.title_tag, []))
    for tag in dialect.title_fallback_tags:
        if title:
            break
        title = _joined(record.get(tag, []))
    return title


def _last(parts: list[str]) -> str:
    """The last non-empty part, which is the one a repeated scalar tag leaves behind."""
    for part in reversed(parts):
        if part:
            return part
    return ""


def _first(parts: list[str]) -> str:
    """The first non-empty part, for a tag whose repeat means an alternate form."""
    for part in parts:
        if part:
            return part
    return ""


def _keywords(record: dict[str, list[str]], dialect: Dialect) -> str:
    """Every keyword the record carries, one comma-separated CSL ``keyword`` value.

    A repeated tag line and a semicolon-separated value both carry one keyword each, so
    RefWorks' one ``K1`` per keyword and ISI's ``KW a; b`` read the same way.
    """
    keywords: list[str] = []
    for tag in dialect.keyword_tags:
        for part in record.get(tag, []):
            for chunk in _KEYWORD_SEPARATOR.split(part):
                if chunk.strip():
                    keywords.append(chunk.strip())
    return ", ".join(keywords)


def _page(record: dict[str, list[str]], dialect: Dialect) -> str:
    """The page range, preferring a range tag over a start/end pair."""
    for tag in dialect.range_page_tags:
        value = _first(record.get(tag, []))
        if value:
            return value
    start = next(
        (value for tag in dialect.start_page_tags if (value := _first(record.get(tag, [])))),
        "",
    )
    end = next(
        (value for tag in dialect.end_page_tags if (value := _first(record.get(tag, [])))),
        "",
    )
    if start and end:
        return f"{start}-{end}"
    return start or end


def _doi(record: dict[str, list[str]], dialect: Dialect) -> str:
    """The DOI from its own tag, else the first one found in a search tag's value."""
    for tag in dialect.doi_tags:
        value = _last(record.get(tag, []))
        if value:
            return _bare_doi(value)
    for tag in dialect.doi_search_tags:
        for part in record.get(tag, []):
            match = _DOI_IN_TEXT.search(part)
            if match is not None:
                return match.group(0).rstrip(".,;)")
    return ""


def _bare_doi(value: str) -> str:
    """A DOI value with its ``doi:`` or ``https://doi.org/`` marker removed."""
    text = value.strip()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi:"):
        if text.lower().startswith(prefix):
            return text[len(prefix) :].strip()
    return text


def _issued(record: dict[str, list[str]], dialect: Dialect) -> tuple[list[int] | None, str]:
    """The issued date parts and the raw value that supplied a month or day.

    The year comes from the first date tag that carries one. A month and day come from
    whichever date value names them, so ``PY 2006`` and ``PD JUN 14`` combine into
    ``[2006, 6, 14]`` instead of losing the finer date.
    """
    year: int | None = None
    for tag in dialect.date_tags:
        for value in record.get(tag, []):
            match = _YEAR.search(value)
            if match is not None:
                year = int(match.group(1))
                break
        if year is not None:
            break
    if year is None:
        return None, ""
    parts = [year]
    raw_date = ""
    for tag in dialect.date_tags:
        for value in record.get(tag, []):
            month, day = _month_day(value)
            if month is not None and len(parts) == 1:
                parts.append(month)
                raw_date = value
                if day is not None:
                    parts.append(day)
    return parts, raw_date


def _month_day(value: str) -> tuple[int | None, int | None]:
    """A month and day from a date value, ``None`` for either that it does not name.

    A day follows only a month written as a name (``JUN 14``); a numeric range such as
    ``06-07`` is a month range and must not be read as a day.
    """
    tokens = [token for token in _DATE_SEPARATOR.split(value.strip()) if token]
    for index, token in enumerate(tokens):
        month = _month_of(token)
        if month is None:
            continue
        day = None
        if not token.isdigit() and index + 1 < len(tokens):
            following = tokens[index + 1]
            if following.isdigit() and 1 <= int(following) <= 31:
                day = int(following)
        return month, day
    return None, None


def _month_of(token: str) -> int | None:
    """A month number or a month name or abbreviation as its number."""
    text = token.strip().lower()
    if text.isdigit() and 1 <= int(text) <= 12:
        return int(text)
    return _MONTHS.get(text[:3])


def _item_type(
    record: dict[str, list[str]], position: int, dialect: Dialect
) -> tuple[str, list[str]]:
    """The CSL type named by the dialect's type tags, else its default.

    Returns the type and any report line. A dialect that sets ``report_unknown_types``
    names the first value it could not place, so a fallback is visible instead of silent.
    """
    unknown = ""
    for tag in dialect.type_tags:
        for value in record.get(tag, []):
            if not value.strip():
                continue
            item_type = dialect.type_names.get(" ".join(value.lower().split()))
            if item_type is not None:
                return item_type, []
            unknown = unknown or value
    if unknown and dialect.report_unknown_types:
        note = (
            f"record {position}: unknown {dialect.name.upper()} record type "
            f"{unknown!r}; imported as {dialect.default_type}"
        )
        return dialect.default_type, [note]
    return dialect.default_type, []
