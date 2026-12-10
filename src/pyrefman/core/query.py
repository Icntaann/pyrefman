"""What a query is, the one fold every text goes through, and the rank it orders by.

A :class:`Query` is a value: an immutable node that can be written down, compared and
combined (ADR-0019). A bare word is a :class:`Term`, which asks whether its text occurs in
what makes a reference recognisable. The text a record contributes — its *search text* —
is built here, folded once, so the scan, the ranking and every later index read the same
form of it (ADR-0020, ADR-0021).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from .model import Reference

#: Version of the fold rule in :func:`fold`. Changing the rule costs a rebuild of every
#: stored search text and of everything built from it, so the version travels with them
#: (ADR-0021).
FOLD_VERSION = 1

#: The combining marks that carry a Latin letter's accent. NFKD keeps them apart from the
#: letter, so removing these alone folds ``é`` to ``e`` while a Japanese voicing mark —
#: which sits outside this block — survives and ``か`` stays apart from ``が``.
_LATIN_COMBINING = range(0x0300, 0x0370)

_WHITESPACE = re.compile(r"\s+")

# What a term may reach, most specific first. The number is the rank, so a smaller value
# sorts earlier.
_IDENTITY, _TITLE, _NAME, _OTHER = range(4)

# How closely a term hit a piece of text, closest first.
_EQUALITY, _PREFIX, _CONTAINMENT = range(3)

#: The rank every reference gets for :class:`MatchAll`: they all sort together.
_EVERYTHING = (0, 0, 0)

#: CSL fields whose value is a list of names, so a bare word reaches every name on a
#: record. The register of field names will own this list.
_NAME_FIELDS = ("author", "editor", "translator", "container-author", "collection-editor")


def fold(text: str) -> str:
    """Reduce text to the form two spellings compare equal in.

    NFKD splits a letter from its accent, the Latin combining marks are dropped,
    ``casefold`` removes case (so ``ß`` becomes ``ss``), NFC recomposes what is left,
    whitespace collapses to one space and the ends are stripped. The script is kept: only
    the Latin diacritics go, so a Japanese ``か`` and ``が`` stay distinct (ADR-0021).

    Parameters
    ----------
    text : str
        Any text, as stored or as typed in a query.

    Returns
    -------
    str
        The folded form. Nothing else in the library folds.
    """
    decomposed = unicodedata.normalize("NFKD", text)
    without_accents = "".join(char for char in decomposed if ord(char) not in _LATIN_COMBINING)
    folded = unicodedata.normalize("NFC", without_accents.casefold())
    return _WHITESPACE.sub(" ", folded).strip()


class Query:
    """A question about which references match.

    The set of nodes is closed: a query that matches everything, a bare term, and later the
    field query and the three ways to combine queries (ADR-0019). Every node is immutable
    and hashable, so a query can be compared, reused and printed back as text.

    Notes
    -----
    Build one through :meth:`term`, :meth:`match_all` or :meth:`from_text`; the text form
    is the serialisation of the value, not the value itself.
    """

    @classmethod
    def term(cls, text: str) -> Query:
        """A bare term: a word or phrase that names no field.

        Parameters
        ----------
        text : str
            The text to look for. It is folded as the term is built, so two spellings of
            one word build the same term.

        Returns
        -------
        Query
            A :class:`Term`.

        Raises
        ------
        ValueError
            If ``text`` is empty or holds nothing that survives the fold.
        """
        return Term(text)

    @classmethod
    def match_all(cls) -> Query:
        """The query every reference matches.

        Returns
        -------
        Query
            :data:`MATCH_ALL`.
        """
        return MATCH_ALL

    @classmethod
    def from_text(cls, text: str) -> Query:
        """Read the text form of a query.

        For now the whole text is one term, and empty text — nothing typed, or only
        whitespace — is the query that matches every record. The field syntax arrives with
        the grammar; until then a word that looks like ``author:smith`` is a term.

        Parameters
        ----------
        text : str
            The text a caller typed.

        Returns
        -------
        Query
            A term, or :class:`MatchAll` for empty text.
        """
        stripped = text.strip()
        return MATCH_ALL if not stripped else Term(stripped)


@dataclass(frozen=True)
class MatchAll(Query):
    """The query that matches every reference, and the empty query's value.

    Notes
    -----
    Every reference ranks the same under it, so ``find`` returns the library's own order.
    :data:`MATCH_ALL` is the one value.
    """

    def __str__(self) -> str:
        """The canonical text: nothing typed.

        Returns
        -------
        str
            The empty string.
        """
        return ""


#: The one value of :class:`MatchAll`. A signature whose default is "every record"
#: names this rather than building an equal second value in the default.
MATCH_ALL = MatchAll()


@dataclass(frozen=True)
class Term(Query):
    """A word or phrase in a query that names no field.

    A term matches when its text occurs in a reference's search text: its title, its keys
    and aliases, the names on it and its identifiers. The text is held folded, which is
    what makes two spellings of one word the same query (ADR-0021).

    Attributes
    ----------
    text : str
        The folded text. ``Müller`` and ``muller`` build the same term.
    """

    text: str

    def __post_init__(self) -> None:
        """Fold the text and refuse a term that has nothing left to look for.

        Raises
        ------
        ValueError
            If the text is empty once folded, because such a term would match every
            record by accident instead of by asking.
        """
        folded = fold(self.text)
        if not folded:
            raise ValueError("a term needs some text that survives the fold")
        object.__setattr__(self, "text", folded)

    def __str__(self) -> str:
        """The canonical text of this term.

        Returns
        -------
        str
            The folded text, which is the value the term holds.
        """
        return self.text


def search_text(reference: Reference) -> str:
    """The folded text a record contributes to a search.

    Parameters
    ----------
    reference : Reference
        The record to describe.

    Returns
    -------
    str
        The folded text: the keys and aliases, the title, the names and the identifiers,
        folded and joined with one space each.
    """
    return " ".join(text for _, text in _parts(reference) if text)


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


def rank(reference: Reference, query: Query) -> tuple[int, int, int] | None:
    """Where a reference sits in the order for a query.

    The tuple is an order, not a score: a smaller value comes first. Its parts are, in
    turn, whether the hit is an exact one on a key, an alias or an identifier, what kind of
    text was hit — identity before title, title before names, names before other — and how
    close the hit is: equality, then prefix, then containment (ADR-0019).

    Parameters
    ----------
    reference : Reference
        The record to place.
    query : Query
        The question.

    Returns
    -------
    tuple of (int, int, int) or None
        The rank, or ``None`` when the reference does not match. Every reference matches
        :class:`MatchAll` with the same rank.
    """
    if isinstance(query, MatchAll):
        return _EVERYTHING
    needle = _term_text(query)
    best: tuple[int, int, int] | None = None
    for group, text in _parts(reference):
        kind = _kind_of(needle, text)
        if kind is None:
            continue
        exact = group == _IDENTITY and kind == _EQUALITY
        candidate = (0 if exact else 1, group, kind)
        if best is None or candidate < best:
            best = candidate
    if best is None and needle in search_text(reference):
        # A term can span two parts that the joined text puts together.
        best = (1, _OTHER, _CONTAINMENT)
    return best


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
        Those the query accepts, ordered by :func:`rank`. Equal ranks keep the order the
        candidates arrived in, so a listing is the library's own order and two calls
        agree; breaking a tie by citation key is the grammar slice's business.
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
        :data:`_EQUALITY`, :data:`_PREFIX` or :data:`_CONTAINMENT`, or ``None`` for no hit.
    """
    if text == needle:
        return _EQUALITY
    if text.startswith(needle):
        return _PREFIX
    if needle in text:
        return _CONTAINMENT
    return None


def _parts(reference: Reference) -> Iterator[tuple[int, str]]:
    """Every folded piece of text a term can reach, with the kind of text it is.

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
    for key in reference.all_keys():
        yield _IDENTITY, fold(key)
    yield _TITLE, fold(reference.title)
    for name in _names(reference):
        yield _NAME, fold(name)
    for scheme, value in reference.identifiers():
        yield _OTHER, fold(scheme)
        yield _IDENTITY, fold(value)


def _names(reference: Reference) -> Iterator[str]:
    """Every name on a record, one spelling at a time.

    Parameters
    ----------
    reference : Reference
        The record to read.

    Yields
    ------
    str
        The family name, the given name, the literal form of a corporate author and the
        joined given-family form, each only when it is there.
    """
    for field_name in _NAME_FIELDS:
        entries = reference.fields.get(field_name) or []
        if not isinstance(entries, list):
            continue
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            family = str(entry.get("family") or "")
            given = str(entry.get("given") or "")
            literal = str(entry.get("literal") or "")
            joined = " ".join(part for part in (given, family) if part) or literal
            for text in (family, given, literal, joined):
                if text:
                    yield text
