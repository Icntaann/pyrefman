"""Whether a reference answers a query, and where it sits in the order.

The scan, the text store and the trigram index all answer through this: ``matches`` says
whether a record answers, ``rank`` places it, and ``matching`` returns what matched, most
specific first. The ranking is an order, not a score — one tuple compared left to right, so
two calls, a reload and any Searcher agree (ADR-0019, ADR-0020).
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator

from .fields import (
    CONTAINMENT,
    EQUALITY,
    FIELDS,
    KEY_KIND,
    NAME_KIND,
    PREFIX,
    FieldSpec,
    closeness,
    field_spec,
    folded_values,
)
from .fold import fold
from .model import Reference
from .query import And, FieldQuery, MatchAll, Not, Or, Query, Term

# What a term may reach, most specific first. The number is the rank, so a smaller value
# sorts earlier.
_IDENTITY, _TITLE, _NAME, _OTHER = range(4)


#: The three parts a reference gets when no positive leaf placed it: under :class:`MatchAll`,
#: and wherever a negation or a disjunction of negations was all that matched. Such records
#: sort together and the citation key then the identity decide between them.
_EVERYTHING = (0, 0, 0)


def matches(reference: Reference, query: Query) -> bool:
    """Whether a reference answers a query.

    Parameters
    ----------
    reference : Reference
        The record to test.
    query : Query
        The question.

    Returns
    -------
    bool
        ``True`` when the query accepts the reference.
    """
    return rank(reference, query) is not None


def rank(reference: Reference, query: Query) -> tuple[int, int, int, str, str] | None:
    """Where a reference sits in the order for a query.

    The tuple is an order, not a score: a smaller value comes first, compared left to right.
    Its parts are, in turn, whether the hit is an exact one on a key, an alias or an
    identifier; what kind of text was hit — identity before title, title before names, names
    before other; how close the hit is — equality, then prefix, then containment; and the
    citation key, then the identity, so that the order is total even where two records share
    a key (ADR-0019). Only an equality is identity: a key or an identifier that merely
    contains the word is other text, so it cannot outrank a title that equals it. Nothing of
    it is a score a caller should read: the order is the answer.

    Parameters
    ----------
    reference : Reference
        The record to place.
    query : Query
        The question.

    Returns
    -------
    tuple of (int, int, int, str, str) or None
        The rank, or ``None`` when the reference does not match. Every reference matches
        :class:`MatchAll` with the same first three parts, so an empty query comes back in
        citation-key order.
    """
    matched, best = _contribution(reference, query)
    if not matched:
        return None
    placement = _EVERYTHING if best is None else best
    return (*placement, reference.citation_key, reference.id)


def _contribution(reference: Reference, query: Query) -> tuple[bool, tuple[int, int, int] | None]:
    """Whether a reference answers a query, and the closest positive hit on it.

    A negation and :class:`MatchAll` decide whether a record matches without saying
    anything about how well it was found, so they contribute no rank of their own. A
    conjunction is as close as its closest child, and a disjunction as close as its
    closest child *that matched*.

    Parameters
    ----------
    reference : Reference
        The record to place.
    query : Query
        The question.

    Returns
    -------
    tuple of (bool, tuple of (int, int, int) or None)
        Whether the reference matches, and the closest rank a positive leaf contributed, or
        ``None`` when no positive leaf did.
    """
    if isinstance(query, MatchAll):
        return True, None
    if isinstance(query, Not):
        matched, _ = _contribution(reference, query.child)
        return not matched, None
    if isinstance(query, (And, Or)):
        closest: tuple[int, int, int] | None = None
        matched_any = False
        for child in query.children:
            matched, placement = _contribution(reference, child)
            if not matched:
                if isinstance(query, And):
                    return False, None
                continue
            matched_any = True
            if placement is not None and (closest is None or placement < closest):
                closest = placement
        if not matched_any:
            return False, None
        return True, closest
    if isinstance(query, FieldQuery):
        placement = _field_rank(reference, query)
        return placement is not None, placement
    needle = _term_text(query)
    best: tuple[int, int, int] | None = None
    for group, text in _term_parts(reference):
        kind = _kind_of(needle, text)
        if kind is None:
            continue
        exact = group == _IDENTITY and kind == EQUALITY
        # Only an equality names the record; a key or an identifier the word merely occurs
        # in is other text, so a title that equals the word still leads.
        placed = group if exact or group != _IDENTITY else _OTHER
        candidate = (0 if exact else 1, placed, kind)
        if best is None or candidate < best:
            best = candidate
    if best is None and needle in _joined_term_text(reference):
        # A term can span two parts that the joined text puts together.
        best = (1, _OTHER, CONTAINMENT)
    return best is not None, best


def matching(references: Iterable[Reference], query: Query) -> list[Reference]:
    """The references that match a query, most specific first.

    Parameters
    ----------
    references : iterable of Reference
        The candidates to consider, such as every stored record.
    query : Query
        The question.

    Returns
    -------
    list of Reference
        Those the query accepts, ordered by :func:`rank`. The tuple is total, so the order
        depends on the records and the query alone: two calls agree, a reload of the same
        library agrees, and an index that narrows the candidates cannot change it.
    """
    ranked = [
        (placement, reference)
        for reference in references
        for placement in (rank(reference, query),)
        if placement is not None
    ]
    ranked.sort(key=lambda entry: entry[0])
    return [reference for _, reference in ranked]


def _term_text(query: Query) -> str:
    """The text a term looks for.

    Parameters
    ----------
    query : Query
        A node of the closed set.

    Returns
    -------
    str
        The text, unfolded.

    Raises
    ------
    TypeError
        If the node is not one this module knows yet.
    """
    if isinstance(query, Term):
        return query.text
    raise TypeError(f"unknown query node: {type(query).__name__}")


def _field_rank(reference: Reference, query: FieldQuery) -> tuple[int, int, int] | None:
    """Where a reference sits in the order for one field query.

    Parameters
    ----------
    reference : Reference
        The record to place.
    query : FieldQuery
        The field, operator and value.

    Returns
    -------
    tuple of (int, int, int) or None
        The rank, or ``None`` when the field's value does not satisfy the comparison.
    """
    spec = field_spec(query.name)
    if spec is None:
        return None
    degree = closeness(reference, spec, query.operator, query.value)
    if degree is None:
        return None
    group = _group_of(spec)
    exact = group == _IDENTITY and degree == EQUALITY
    placed = group if exact or group != _IDENTITY else _OTHER
    return (0 if exact else 1, placed, degree)


def _group_of(spec: FieldSpec) -> int:
    """Which kind of text a field hit belongs to, for the rank.

    Parameters
    ----------
    spec : FieldSpec
        The register row that was hit.

    Returns
    -------
    int
        :data:`_IDENTITY`, :data:`_TITLE`, :data:`_NAME` or :data:`_OTHER`.
    """
    if spec.kind == KEY_KIND or spec.name in ("DOI", "ISBN"):
        return _IDENTITY
    if spec.name == "title":
        return _TITLE
    if spec.kind == NAME_KIND:
        return _NAME
    return _OTHER


def _kind_of(needle: str, text: str) -> int | None:
    """How closely a folded term hit a folded piece of text.

    Parameters
    ----------
    needle : str
        The folded term.
    text : str
        One folded part of a record's search text.

    Returns
    -------
    int or None
        :data:`EQUALITY`, :data:`PREFIX` or :data:`CONTAINMENT`, or ``None`` for no hit.
    """
    if text == needle:
        return EQUALITY
    if text.startswith(needle):
        return PREFIX
    if needle in text:
        return CONTAINMENT
    return None


def _term_parts(reference: Reference) -> Iterator[tuple[int, str]]:
    """Every folded piece of text a bare term reaches, with the kind of text it is.

    A term names no field, so it reaches only what makes a reference recognisable: its
    title, every key and alias, every name spelling and its identifiers. Anything else a
    record carries — an abstract, a publisher, a note, a filed collection — is answered
    only when a query names the field.

    Parameters
    ----------
    reference : Reference
        The record to describe.

    Yields
    ------
    tuple of (int, str)
        One of :data:`_IDENTITY`, :data:`_TITLE`, :data:`_NAME` or :data:`_OTHER`, and the
        folded text.
    """
    for spec in FIELDS.values():
        if not _term_addressable(spec):
            continue
        yield from _spec_parts(reference, spec)
    yield from _identifier_parts(reference)


def _term_addressable(spec: FieldSpec) -> bool:
    """Whether a bare word reaches what one register row names.

    Parameters
    ----------
    spec : FieldSpec
        The register row.

    Returns
    -------
    bool
        ``True`` for the title, the keys and aliases, and the name lists. The identifiers
        travel beside the register, in :meth:`Reference.identifiers`.
    """
    return spec.name == "title" or spec.kind in (KEY_KIND, NAME_KIND)


def _spec_parts(reference: Reference, spec: FieldSpec) -> Iterator[tuple[int, str]]:
    """One register row's folded values, each with the kind of text it is."""
    group = _group_of(spec)
    for folded in folded_values(reference, spec):
        yield group, folded


def _identifier_parts(reference: Reference) -> Iterator[tuple[int, str]]:
    """A record's identifiers, the value as identity and the scheme as other text."""
    for scheme, value in reference.identifiers():
        yield _IDENTITY, fold(value)
        yield _OTHER, fold(scheme)


def _joined_term_text(reference: Reference) -> str:
    """The term-addressable text of a record, joined so a phrase may span two parts.

    Parameters
    ----------
    reference : Reference
        The record to describe.

    Returns
    -------
    str
        Every part a bare term reaches, one space apart.
    """
    return " ".join(text for _, text in _term_parts(reference) if text)
