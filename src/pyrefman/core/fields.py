"""The field register: which names a query may use, and how their values are read.

A register row says what kind of value one field holds, which operators it admits and which
names alias it. Reading a record's value and answering a comparison against it belong here
too, because the kind decides both — and so does the search text a record contributes, which
is every field's value folded once, plus the folded needle a comparison can be narrowed with.
"""

from __future__ import annotations

import operator as _operator
import re
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import PurePosixPath

from .fold import fold
from .model import Reference

# How closely a value answered a comparison, closest first. A bare term and a field query are
# placed by the same scale.
EQUALITY, PREFIX, CONTAINMENT = range(3)


# The kinds of value the register distinguishes. The kind decides how a field's value is
# read off a reference and how a value typed in a query compares against it.
TEXT_KIND = "text"
NAME_KIND = "name"
DATE_KIND = "date"
NUMBER_KIND = "number"
KEY_KIND = "key"
COLLECTION_KIND = "collection"
TYPE_KIND = "type"
ATTACHMENT_KIND = "attachment"


# What each kind of field admits. A bare value is compared the way the kind says; a value
# with an operator asks for that comparison alone.
_TEXT_OPERATORS = frozenset({"", "==", "^", "~"})
_NUMBER_OPERATORS = frozenset({"", "==", "^", "~", ">", ">=", "<", "<="})
_DATE_OPERATORS = frozenset({"", "==", ">", ">=", "<", "<="})
_COLLECTION_OPERATORS = frozenset({"", "==", "^", "~"})


# The comparisons an ordering operator applies. A number compares as a number and text as
# text, so one table serves both.
_ORDERING = {"<": _operator.lt, "<=": _operator.le, ">": _operator.gt, ">=": _operator.ge}


#: A date the query may name: a year, a year and a month, or a full date.
_DATE_PATTERN = re.compile(r"^(\d{1,4})(?:-(\d{1,2})(?:-(\d{1,2}))?)?$")


@dataclass(frozen=True, kw_only=True)
class FieldSpec:
    """What the register knows about one field name.

    Attributes
    ----------
    name : str
        The canonical spelling, which is what a query prints and what the reader of the
        record looks for.
    kind : str
        ``text``, ``name``, ``date``, ``number``, ``key``, ``collection``, ``type`` or
        ``attachment``. The kind decides how the value is read and compared.
    operators : frozenset of str
        The operators the field admits, the empty string included for the default
        comparison.
    aliases : tuple of str
        Other names that resolve to this field.
    default_operator : str
        The operator a bare value is compared with. Empty means containment for text and
        names, equality for dates and numbers, and membership for a collection.
    """

    name: str
    kind: str
    operators: frozenset[str]
    aliases: tuple[str, ...] = ()
    default_operator: str = ""


def _text_rows(*names: str) -> tuple[FieldSpec, ...]:
    """Build text rows that compare as folded text.

    Parameters
    ----------
    names : str
        The canonical CSL spellings.

    Returns
    -------
    tuple of FieldSpec
        One row per name.
    """
    return tuple(FieldSpec(name=name, kind=TEXT_KIND, operators=_TEXT_OPERATORS) for name in names)


def _name_rows(*names: str) -> tuple[FieldSpec, ...]:
    """Build name-list rows.

    Parameters
    ----------
    names : str
        The canonical CSL spellings.

    Returns
    -------
    tuple of FieldSpec
        One row per name.
    """
    return tuple(FieldSpec(name=name, kind=NAME_KIND, operators=_TEXT_OPERATORS) for name in names)


def _date_rows(*names: str) -> tuple[FieldSpec, ...]:
    """Build date rows.

    Parameters
    ----------
    names : str
        The canonical CSL spellings.

    Returns
    -------
    tuple of FieldSpec
        One row per name.
    """
    return tuple(FieldSpec(name=name, kind=DATE_KIND, operators=_DATE_OPERATORS) for name in names)


def _number_rows(*names: str) -> tuple[FieldSpec, ...]:
    """Build number rows.

    Parameters
    ----------
    names : str
        The canonical CSL spellings.

    Returns
    -------
    tuple of FieldSpec
        One row per name.
    """
    return tuple(
        FieldSpec(name=name, kind=NUMBER_KIND, operators=_NUMBER_OPERATORS) for name in names
    )


#: The field register: every name a query may use, and what the value is. CSL's 1.0.2
#: variable set supplies the row of each field the standard spells; the model's own four —
#: ``key``, ``collection``, ``type`` and ``attachment`` — sit beside them. A CSL field the
#: register does not otherwise classify compares as text, which is why the full variable set
#: is written out here rather than looked up: a field added to CSL is addressable by adding
#: one row, and a name that is absent is not a field.
FIELDS: dict[str, FieldSpec] = {
    spec.name: spec
    for spec in (
        # CSL title variables. ``title`` leads the ranking; the rest compare as text.
        FieldSpec(name="title", kind=TEXT_KIND, operators=_TEXT_OPERATORS),
        FieldSpec(
            name="container-title",
            kind=TEXT_KIND,
            operators=_TEXT_OPERATORS,
            aliases=("journal",),
        ),
        *_text_rows(
            "collection-title",
            "container-title-short",
            "original-title",
            "part-title",
            "reviewed-title",
            "title-short",
            "volume-title",
        ),
        # CSL string variables.
        *_text_rows(
            "abstract",
            "annote",
            "archive",
            "archive-place",
            "archive_collection",
            "archive_location",
            "authority",
            "call-number",
            "citation-label",
            "dimensions",
            "division",
            "DOI",
            "event",
            "event-place",
            "event-title",
            "genre",
            "ISBN",
            "ISSN",
            "jurisdiction",
            "keyword",
            "language",
            "license",
            "medium",
            "note",
            "original-publisher",
            "original-publisher-place",
            "PMCID",
            "PMID",
            "publisher",
            "publisher-place",
            "references",
            "reviewed-genre",
            "scale",
            "source",
            "status",
            "URL",
            "year-suffix",
            "arXiv",
        ),
        # CSL number variables that the register keeps as text, and ``page``, which is a
        # whole label rather than a number: a bare value is the label, never a substring.
        *_text_rows(
            "chapter-number",
            "citation-number",
            "collection-number",
            "edition",
            "first-reference-note-number",
            "locator",
            "number",
            "number-of-volumes",
            "page-first",
            "part-number",
            "printing-number",
            "section",
            "supplement-number",
        ),
        FieldSpec(name="page", kind=TEXT_KIND, operators=_TEXT_OPERATORS, default_operator="=="),
        # CSL number variables the register compares as numbers.
        *_number_rows("volume", "issue", "number-of-pages"),
        # CSL name variables. A value matches on family, given, literal and joined form.
        FieldSpec(name="author", kind=NAME_KIND, operators=_TEXT_OPERATORS, aliases=("by",)),
        *_name_rows(
            "chair",
            "collection-editor",
            "compiler",
            "composer",
            "container-author",
            "contributor",
            "curator",
            "director",
            "editor",
            "editor-translator",
            "editorial-director",
            "executive-producer",
            "guest",
            "host",
            "illustrator",
            "interviewer",
            "narrator",
            "organizer",
            "original-author",
            "performer",
            "producer",
            "recipient",
            "reviewed-author",
            "script-writer",
            "series-creator",
            "translator",
        ),
        # CSL date variables.
        FieldSpec(name="issued", kind=DATE_KIND, operators=_DATE_OPERATORS, aliases=("year",)),
        *_date_rows("accessed", "available-date", "event-date", "original-date", "submitted"),
        # The model's own fields.
        FieldSpec(name="key", kind=KEY_KIND, operators=_TEXT_OPERATORS, aliases=("citation-key",)),
        FieldSpec(name="collection", kind=COLLECTION_KIND, operators=_COLLECTION_OPERATORS),
        FieldSpec(name="type", kind=TYPE_KIND, operators=_TEXT_OPERATORS),
        FieldSpec(name="attachment", kind=ATTACHMENT_KIND, operators=_TEXT_OPERATORS),
    )
}


def _aliases() -> dict[str, FieldSpec]:
    """Index the register by canonical name and by alias, case-folded.

    Returns
    -------
    dict of (str, FieldSpec)
        Every spelling that resolves to a row.
    """
    by_name: dict[str, FieldSpec] = {}
    for spec in FIELDS.values():
        by_name[spec.name.casefold()] = spec
        for alias in spec.aliases:
            by_name[alias.casefold()] = spec
    return by_name


_FIELD_NAMES = _aliases()


def field_spec(name: str) -> FieldSpec | None:
    """The register row a field name resolves to.

    Parameters
    ----------
    name : str
        A canonical CSL spelling or a model field name, in any case.

    Returns
    -------
    FieldSpec or None
        The row, or ``None`` when the name is not a field a query may name. Such a word
        stays a :class:`Term`.
    """
    return _FIELD_NAMES.get(name.strip().casefold())


def folded_pattern(kind: str, value: str) -> str:
    """The pattern a regular-expression comparison compiles.

    The text a record contributes is folded, so the pattern is folded the same way before
    it is compiled; a collection's pattern is compared against folder paths, whose
    trailing separator is dropped.

    Parameters
    ----------
    kind : str
        The kind of the field whose value the pattern compares.
    value : str
        The value as the query wrote it.

    Returns
    -------
    str
        The folded pattern.
    """
    return fold(value.strip().rstrip("/")) if kind == COLLECTION_KIND else fold(value)


def closeness(reference: Reference, spec: FieldSpec, operator: str, value: str) -> int | None:
    """How closely one reference's field satisfies a comparison.

    Parameters
    ----------
    reference : Reference
        The record to compare.
    spec : FieldSpec
        The field's register row.
    operator : str
        The operator the query names, or empty for the field's default comparison.
    value : str
        The value to compare against.

    Returns
    -------
    int or None
        :data:`EQUALITY`, :data:`PREFIX`, :data:`CONTAINMENT`, or ``None`` for no match.
    """
    if not operator and spec.default_operator:
        operator = spec.default_operator
    if spec.kind == COLLECTION_KIND:
        return _collection_closeness(reference.collections, operator, value)
    if spec.kind == DATE_KIND:
        return _date_closeness(reference.fields.get(spec.name), operator, value)
    atoms = _field_atoms(reference, spec)
    if spec.kind == NUMBER_KIND:
        return _number_closeness(atoms, operator, value)
    return _atoms_closeness(atoms, operator, value)


def _atoms_closeness(atoms: Iterable[str], operator: str, value: str) -> int | None:
    """The closest hit among one field's atoms.

    Parameters
    ----------
    atoms : iterable of str
        Every spelling the field carries on the record.
    operator : str
        The comparison to apply.
    value : str
        The value to compare against.

    Returns
    -------
    int or None
        The closest :data:`EQUALITY`, :data:`PREFIX` or :data:`CONTAINMENT`, or
        ``None`` for no hit.
    """
    best: int | None = None
    for atom in atoms:
        closeness = _text_closeness(value, operator, atom)
        if closeness is not None and (best is None or closeness < best):
            best = closeness
            if best == EQUALITY:
                break
    return best


def _text_closeness(needle: str, operator: str, text: str) -> int | None:
    """How closely a folded text value hits one folded atom.

    Parameters
    ----------
    needle : str
        The value from the query.
    operator : str
        ``==`` for equality, ``^`` for a prefix, ``~`` for a regular expression, an
        ordering operator for a text comparison, or empty for containment.
    text : str
        One folded value of the field.

    Returns
    -------
    int or None
        The closeness, or ``None`` for no hit.
    """
    wanted = fold(needle)
    haystack = fold(text)
    if operator in ("", "=="):
        if haystack == wanted:
            return EQUALITY
        if not operator and wanted in haystack:
            return CONTAINMENT
        return None
    if operator == "^":
        return PREFIX if haystack.startswith(wanted) else None
    if operator == "~":
        # The pattern was compiled when the field query was built.
        return CONTAINMENT if re.search(wanted, haystack) else None
    if operator in _ORDERING:
        return CONTAINMENT if _ORDERING[operator](haystack, wanted) else None
    return None


def _number_closeness(atoms: Iterable[str], operator: str, value: str) -> int | None:
    """How closely one number field satisfies a comparison.

    A value that parses as a number compares numerically; one that does not falls back to
    text, so ``volume:9`` is not ``volume:10`` and ``volume:unpaginated`` still matches.

    Parameters
    ----------
    atoms : iterable of str
        The field's stored value, as text.
    operator : str
        The comparison to apply.
    value : str
        The value to compare against.

    Returns
    -------
    int or None
        The closeness, or ``None`` for no hit.
    """
    wanted = _decimal(value)
    best: int | None = None
    for atom in atoms:
        actual = _decimal(atom)
        closeness: int | None
        if operator in ("", "=="):
            if wanted is not None and actual is not None:
                closeness = EQUALITY if actual == wanted else None
            else:
                closeness = _text_closeness(value, operator, atom)
        elif operator in _ORDERING:
            if wanted is not None and actual is not None:
                hit = _ORDERING[operator](actual, wanted)
            else:
                hit = _ORDERING[operator](fold(atom), fold(value))
            closeness = CONTAINMENT if hit else None
        else:
            closeness = _text_closeness(value, operator, atom)
        if closeness is not None and (best is None or closeness < best):
            best = closeness
            if best == EQUALITY:
                break
    return best


def _date_closeness(field_value: object, operator: str, value: str) -> int | None:
    """How closely one date field satisfies a comparison.

    The record's date is truncated to the granularity the query value names, so ``year:2020``
    matches ``2020-03-04`` and ``year:<=1999`` includes ``1999-12-31``.

    Parameters
    ----------
    field_value : object
        The stored CSL date value, normally a dict with ``date-parts``.
    operator : str
        The comparison to apply, or empty for equality.
    value : str
        The date the query names, such as ``2020``, ``2020-03`` or ``2020-03-04``.

    Returns
    -------
    int or None
        The closeness, or ``None`` for no hit.
    """
    wanted = _date_parts(value)
    if wanted is None:
        return _atoms_closeness(_date_forms(field_value), operator, value)
    best: int | None = None
    for parts in _record_dates(field_value):
        truncated = parts[: len(wanted)]
        if operator in ("", "=="):
            closeness = EQUALITY if truncated == wanted else None
        elif operator in _ORDERING:
            hit = _ORDERING[operator](truncated, wanted)
            closeness = CONTAINMENT if hit else None
        else:
            closeness = None
        if closeness is not None and (best is None or closeness < best):
            best = closeness
            if best == EQUALITY:
                break
    return best


def _collection_closeness(paths: Iterable[str], operator: str, value: str) -> int | None:
    """How closely a record's collection paths satisfy a comparison.

    The separator is part of the prefix, so ``Konferenzen`` covers ``Konferenzen/2024``
    but not ``Konferenzen2``.

    Parameters
    ----------
    paths : iterable of str
        The paths the record is filed under.
    operator : str
        ``==`` for one exact path, ``~`` for a regular expression, or empty or ``^`` for
        the named path and everything beneath it.
    value : str
        The path the query names.

    Returns
    -------
    int or None
        The closeness, or ``None`` for no hit.
    """
    wanted = fold(value.strip().rstrip("/"))
    if not wanted:
        return None
    beneath = wanted + "/"
    best: int | None = None
    for path in paths:
        haystack = fold(path)
        if operator in ("", "^"):
            if haystack == wanted:
                closeness = EQUALITY
            elif haystack.startswith(beneath):
                closeness = PREFIX
            else:
                closeness = None
        elif operator == "==":
            closeness = EQUALITY if haystack == wanted else None
        elif operator == "~":
            # The pattern was compiled when the field query was built.
            closeness = CONTAINMENT if re.search(wanted, haystack) else None
        else:
            closeness = None
        if closeness is not None and (best is None or closeness < best):
            best = closeness
            if best == EQUALITY:
                break
    return best


def folded_values(reference: Reference, spec: FieldSpec) -> Iterator[str]:
    """The folded spellings of one field's value on a reference.

    Parameters
    ----------
    reference : Reference
        The record to read.
    spec : FieldSpec
        The field's register row.

    Yields
    ------
    str
        One folded spelling at a time; a value that folds to nothing is left out.
    """
    for atom in _field_atoms(reference, spec):
        folded = fold(atom)
        if folded:
            yield folded


def _field_atoms(reference: Reference, spec: FieldSpec) -> Iterator[str]:
    """Every spelling of one field's value on a reference.

    Parameters
    ----------
    reference : Reference
        The record to read.
    spec : FieldSpec
        The field's register row.

    Yields
    ------
    str
        One spelling at a time, in the form the comparison reads.
    """
    if spec.kind == KEY_KIND:
        yield from reference.all_keys()
    elif spec.kind == TYPE_KIND:
        yield reference.type
    elif spec.kind == COLLECTION_KIND:
        yield from reference.collections
    elif spec.kind == ATTACHMENT_KIND:
        for attachment in reference.attachments:
            if not attachment.path:
                continue
            yield attachment.path
            name = PurePosixPath(attachment.path).name
            if name != attachment.path:
                yield name
    elif spec.kind == NAME_KIND:
        yield from _name_forms(reference.fields.get(spec.name))
    elif spec.kind == DATE_KIND:
        yield from _date_forms(reference.fields.get(spec.name))
    else:
        value = reference.fields.get(spec.name)
        if isinstance(value, str):
            if value.strip():
                yield value
        elif isinstance(value, (int, float)) and not isinstance(value, bool):
            yield str(value)
        elif isinstance(value, list):
            for item in value:
                if isinstance(item, (str, int, float)) and not isinstance(item, bool):
                    yield str(item)


def _name_forms(entries: object) -> Iterator[str]:
    """Every way one name-list field spells each of its names.

    Parameters
    ----------
    entries : object
        The stored value, normally a list of dicts.

    Yields
    ------
    str
        The family, given, literal, joined given-family and display family-given form,
        each only when it is there.
    """
    if not isinstance(entries, list):
        return
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        family = str(entry.get("family") or "")
        given = str(entry.get("given") or "")
        literal = str(entry.get("literal") or "")
        joined = " ".join(part for part in (given, family) if part) or literal
        display = f"{family}, {given}" if family and given else (family or given or literal)
        for text in (family, given, literal, joined, display):
            if text:
                yield text


def _date_forms(value: object) -> Iterator[str]:
    """The text spellings of one stored date.

    Parameters
    ----------
    value : object
        The stored CSL date value, normally a dict with ``date-parts``.

    Yields
    ------
    str
        The literal form when there is one, then the year and each longer granularity.
    """
    if not isinstance(value, dict):
        return
    literal = value.get("literal")
    if isinstance(literal, str) and literal.strip():
        yield literal
    for parts in _record_dates(value):
        yield str(parts[0])
        if len(parts) >= 2:
            yield f"{parts[0]}-{parts[1]:02d}"
        if len(parts) >= 3:
            yield f"{parts[0]}-{parts[1]:02d}-{parts[2]:02d}"


def _record_dates(value: object) -> list[tuple[int, ...]]:
    """The date-part tuples a stored CSL date carries.

    Parameters
    ----------
    value : object
        The stored value. Anything that is not a date dict yields nothing.

    Returns
    -------
    list of tuple of int
        One tuple per date, empty when the value carries no readable parts.
    """
    if not isinstance(value, dict):
        return []
    parts = value.get("date-parts")
    if not isinstance(parts, list):
        return []
    dates: list[tuple[int, ...]] = []
    for entry in parts:
        if not isinstance(entry, list) or not entry:
            continue
        try:
            dates.append(tuple(int(part) for part in entry if part is not None))
        except (TypeError, ValueError):
            continue
    return dates


def _date_parts(value: str) -> tuple[int, ...] | None:
    """Read a date the query names.

    Parameters
    ----------
    value : str
        ``2020``, ``2020-03`` or ``2020-03-04``.

    Returns
    -------
    tuple of int or None
        The parts at the granularity the value names, or ``None`` when the value is not a
        date and compares as text instead.
    """
    match = _DATE_PATTERN.match(value.strip())
    if match is None:
        return None
    parts = tuple(int(part) for part in match.groups() if part is not None)
    if len(parts) >= 2 and not 1 <= parts[1] <= 12:
        return None
    if len(parts) >= 3 and not 1 <= parts[2] <= 31:
        return None
    return parts


def _decimal(value: str) -> Decimal | None:
    """Read a number, when the text is one.

    Parameters
    ----------
    value : str
        The text to read.

    Returns
    -------
    Decimal or None
        The number, or ``None`` when the text is not a finite number.
    """
    try:
        number = Decimal(value.strip())
    except (InvalidOperation, ValueError):
        return None
    return number if number.is_finite() else None


def search_text(reference: Reference) -> str:
    """The folded text a record contributes to a search.

    Every field the register names is here, in the spellings its kind carries, plus every
    identifier; a query that names a field can therefore be narrowed against this text.

    Parameters
    ----------
    reference : Reference
        The record to describe.

    Returns
    -------
    str
        The folded text, joined with one space each.
    """
    parts = [folded for spec in FIELDS.values() for folded in folded_values(reference, spec)]
    parts.extend(_identifier_text(reference))
    return " ".join(parts)


def _identifier_text(reference: Reference) -> Iterator[str]:
    """A record's identifiers, each value and its scheme, folded."""
    for scheme, value in reference.identifiers():
        for text in (value, scheme):
            folded = fold(text)
            if folded:
                yield folded


#: The comparisons whose match implies the folded value occurs in the search text: an
#: equality, a prefix, or a value with no operator at all. A regular expression and an
#: ordering comparison can match text the value is not part of.
INDEXED_COMPARISONS = frozenset({"", "==", "^"})


def _collection_needle(value: str) -> str:
    """The needle a collection comparison must contain: the path without its last separator."""
    return fold(value.strip().rstrip("/"))


#: How a kind of field turns a value into the folded needle its comparison must contain.
#: Every kind is in this table or in :data:`UNNARROWABLE_KINDS`.
_NEEDLES: dict[str, Callable[[str], str]] = {
    TEXT_KIND: fold,
    NAME_KIND: fold,
    KEY_KIND: fold,
    TYPE_KIND: fold,
    ATTACHMENT_KIND: fold,
    COLLECTION_KIND: _collection_needle,
}

#: The kinds whose folded value the search text carries, so a comparison can be narrowed.
NARROWABLE_KINDS = frozenset(_NEEDLES)

#: The kinds the text cannot answer: a date and a number compare by value, so ``2020-3``
#: equals ``2020-03`` without occurring in it.
UNNARROWABLE_KINDS = frozenset({DATE_KIND, NUMBER_KIND})


def narrowing_needle(spec: FieldSpec, operator: str, value: str) -> str | None:
    """The folded text a matching comparison cannot avoid containing.

    A Searcher narrows from the search text, so a comparison it answers has to imply that
    the value occurs there. This is the one place that decides which comparisons do: the
    store asks rather than keeping its own spelling of the kinds.

    Parameters
    ----------
    spec : FieldSpec
        The register row the query names.
    operator : str
        The comparison, or empty for the field's own default.
    value : str
        The value the comparison names.

    Returns
    -------
    str or None
        The folded text, or ``None`` when the text cannot answer the comparison: a regular
        expression, an ordering comparison, or a kind that compares by value.
    """
    if operator not in INDEXED_COMPARISONS:
        return None
    needle = _NEEDLES.get(spec.kind)
    return None if needle is None else needle(value)
