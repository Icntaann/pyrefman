"""What a query is, the one fold every text goes through, and the rank it orders by.

A :class:`Query` is a value: an immutable node that can be written down, compared and
combined (ADR-0019). A bare word is a :class:`Term`, which asks whether its text occurs in
what makes a reference recognisable. The text a record contributes — its *search text* —
is built here, folded once, so the scan, the ranking and every later index read the same
form of it (ADR-0020, ADR-0021).
"""

from __future__ import annotations

import operator as _operator
import re
import unicodedata
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import PurePosixPath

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

#: The three parts a reference gets when no positive leaf placed it: under :class:`MatchAll`,
#: and wherever a negation or a disjunction of negations was all that matched. Such records
#: sort together and the citation key then the identity decide between them.
_EVERYTHING = (0, 0, 0)

# The kinds of value the register distinguishes. The kind decides how a field's value is
# read off a reference and how a value typed in a query compares against it.
_TEXT_KIND = "text"
_NAME_KIND = "name"
_DATE_KIND = "date"
_NUMBER_KIND = "number"
_KEY_KIND = "key"
_COLLECTION_KIND = "collection"
_TYPE_KIND = "type"
_ATTACHMENT_KIND = "attachment"

# The operators a value may start with, longest first so ``<=`` wins over ``<``. The empty
# operator is the default comparison, which each kind defines for itself.
_OPERATOR_PREFIXES = ("==", ">=", "<=", "^", "~", ">", "<")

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

#: The words the grammar reserves for itself. A term that spells one prints quoted, so that
#: printing a query and reading it back stays inverse.
_RESERVED = frozenset({"and", "or", "not"})


class QuerySyntaxError(ValueError):
    """A query's text does not form a query.

    The text was read as a query and broke it: a parenthesis or a quote was left open, a
    connective or an operator lost its word, or a field name was followed by nothing. The
    message names the part that was wrong, so the caller can say what to fix.

    Notes
    -----
    A word that merely looks like a field — ``Nature: a review``, ``10.1234/x`` — is a
    term, not an error. Only text that cannot be read as any query raises.
    """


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


def _escaped(text: str) -> str:
    """Write text between quotes, so that reading it back gives it unchanged.

    Parameters
    ----------
    text : str
        The text to write.

    Returns
    -------
    str
        The text with ``\\`` and ``"`` escaped, without the surrounding quotes.
    """
    return text.replace("\\", "\\\\").replace('"', '\\"')


def _is_plain(text: str) -> bool:
    """Whether one value can be written without quotes.

    A value written bare ends at whitespace, a parenthesis or the end, and a parenthesis,
    a quote or a backslash would be read as the grammar's own; so those need quotes.

    Parameters
    ----------
    text : str
        The value to write.

    Returns
    -------
    bool
        ``True`` when the value may be written as one bare word.
    """
    return bool(text) and not any(char.isspace() or char in '"\\()' for char in text)


def _printed_term(text: str) -> str:
    """Write a term so that reading it back builds the same term.

    Parameters
    ----------
    text : str
        The folded text of the term.

    Returns
    -------
    str
        The text bare, or quoted with its escapes, whichever reads back unchanged.
    """
    head, colon, _ = text.partition(":")
    looks_like_a_field = bool(colon) and field_spec(head) is not None
    plain = _is_plain(text) and text not in _RESERVED and not text.startswith("-")
    if plain and not looks_like_a_field:
        return text
    return f'"{_escaped(text)}"'


def _printed_value(operator: str, value: str) -> str:
    """Write a field's value so that reading it back builds the same field query.

    Parameters
    ----------
    operator : str
        The operator written in front of the value, empty for the default comparison.
    value : str
        The value to write.

    Returns
    -------
    str
        The value bare, or quoted with its escapes, whichever reads back unchanged. A
        value joins the operator written before it, so ``>`` followed by ``=x`` would read
        back as ``>=`` and has to be quoted.
    """
    written = _split_written_value((_Chunk(operator + value, False),))
    if _is_plain(value) and written == (operator, value):
        return value
    return f'"{_escaped(value)}"'


class Query:
    """A question about which references match.

    The set of nodes is closed: a query that matches everything, a bare term, a field query,
    and the three ways to combine them — :class:`And`, :class:`Or` and :class:`Not`
    (ADR-0019). Every node is immutable and hashable, so a query can be compared, reused
    and printed back as text. ``&`` conjoins, ``|`` disjoins and ``~`` negates, and each
    one canonicalises the node it builds.

    Notes
    -----
    Build one through :meth:`term`, :meth:`field`, :meth:`match_all` or :meth:`from_text`;
    the text form is the serialisation of the value, not the value itself. Negation has one
    spelling in the value: ``not term`` and ``-term`` build the same :class:`Not`.
    """

    @classmethod
    def term(cls, text: str) -> Query:
        """A bare term: a word or phrase that names no field.

        Parameters
        ----------
        text : str
            The text to look for. It is folded as the term is built, so two spellings of
            one word build the same term. A term prints quoted when its text would
            otherwise read as a field query or a connective.

        Returns
        -------
        Query
            A :class:`Term`.

        Raises
        ------
        ValueError
            If ``text`` is empty or holds nothing that survives the fold.
        """
        return Term(text=text)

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
    def field(cls, name: str, operator: str = "", value: str = "") -> Query:
        """A query that names one field and compares its value.

        Parameters
        ----------
        name : str
            A field name the register knows, in any case. An alias resolves to the field
            it names.
        operator : str, optional
            One of the operators the field admits — ``==``, ``^``, ``~``, ``>``, ``>=``,
            ``<`` or ``<=``. Empty, the default, compares the way the field's kind says.
        value : str
            The value to compare the field's own value against, as a caller would type it.

        Returns
        -------
        Query
            A :class:`FieldQuery`.

        Raises
        ------
        QuerySyntaxError
            If the name is not in the register, the field does not admit the operator, or
            the value is empty.
        """
        return FieldQuery(name=name, operator=operator, value=value)

    @classmethod
    def collection(cls, path: str) -> Query:
        """A query that names a collection and everything filed beneath it.

        A collection is a field like any other, so this builds the same value
        ``collection:<path>`` reads as, without quoting a path that holds spaces or a
        character the text form gives a meaning to.

        Parameters
        ----------
        path : str
            The slash-separated path, such as ``Konferenzen`` or ``Konferenzen/2024``.
            The separators are part of the membership, so ``Konferenzen`` covers
            ``Konferenzen/2024`` and not ``Konferenzen2``.

        Returns
        -------
        Query
            A :class:`FieldQuery` for ``collection`` with the field's own comparison.

        Raises
        ------
        QuerySyntaxError
            If the path is empty.
        """
        return FieldQuery(name="collection", value=path)

    @classmethod
    def from_text(cls, text: str) -> Query:
        """Read the text form of a query.

        Empty text — nothing typed, or only whitespace — is the query that matches every
        record. ``field:value`` names a field the register knows, with an operator after
        the colon when the value carries one; a word whose head is not a register name is a
        bare term, colon and all, so ``Nature: a review`` searches for its three words.
        Adjacent words are conjoined, ``or`` disjoins and binds looser than the conjunction,
        ``not`` and a leading ``-`` negate the primary they stand in front of, and
        parentheses group.

        Parameters
        ----------
        text : str
            The text a caller typed.

        Returns
        -------
        Query
            The value the text stands for.

        Raises
        ------
        QuerySyntaxError
            If the text does not form a query.
        """
        return parse(text)

    def __and__(self, other: object) -> Query:
        """Conjoin this query with another.

        Parameters
        ----------
        other : object
            The query to conjoin.

        Returns
        -------
        Query
            The canonical conjunction: nested conjunctions flattened, a repeated child kept
            once, children in their canonical order, and a single child standing for itself.

        Raises
        ------
        TypeError
            If ``other`` is not a query.
        """
        if not isinstance(other, Query):
            raise TypeError(f"a query conjoins another query, not {type(other).__name__}")
        return _conjunction((self, other))

    def __or__(self, other: object) -> Query:
        """Disjoin this query with another.

        Parameters
        ----------
        other : object
            The query to disjoin.

        Returns
        -------
        Query
            The canonical disjunction, built the way :meth:`__and__` builds a conjunction.

        Raises
        ------
        TypeError
            If ``other`` is not a query.
        """
        if not isinstance(other, Query):
            raise TypeError(f"a query disjoins another query, not {type(other).__name__}")
        return _disjunction((self, other))

    def __invert__(self) -> Query:
        """Negate this query.

        Returns
        -------
        Query
            The :class:`Not` of this query, or this query itself when it is already
            negated, because two negations cancel.
        """
        return _negation(self)


@dataclass(frozen=True, kw_only=True)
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


@dataclass(frozen=True, kw_only=True)
class Term(Query):
    """A word or phrase in a query that names no field.

    A term matches when its text occurs in a reference's search text: every field the
    register names, each in the spellings its kind carries. The text is held folded, which
    is what makes two spellings of one word the same query (ADR-0021).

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
            The folded text, bare where it reads back unchanged and quoted otherwise.
        """
        return _printed_term(self.text)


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


@dataclass(frozen=True, kw_only=True)
class FieldQuery(Query):
    """A query that names one field and compares its value.

    The register decides whether the name exists and which operators the field's kind
    admits, so a field query is only built for a name that can be answered (ADR-0019).

    Attributes
    ----------
    name : str
        The canonical field name, in the register's spelling.
    operator : str
        ``==``, ``^``, ``~``, ``>``, ``>=``, ``<``, ``<=``, or empty for the field's
        default comparison.
    value : str
        The value to compare against, as typed, with its operator removed.
    """

    name: str
    operator: str = ""
    value: str = ""

    def __post_init__(self) -> None:
        """Resolve the name and check the operator and the value.

        Raises
        ------
        QuerySyntaxError
            If the name is not in the register, the field does not admit the operator, the
            value is empty, or the value is not a regular expression Python accepts.
        """
        spec = field_spec(self.name)
        if spec is None:
            raise QuerySyntaxError(f"{self.name!r} is not a field a query may name")
        if self.operator not in spec.operators:
            raise QuerySyntaxError(f"the field {spec.name!r} does not admit {self.operator!r}")
        value = self.value.strip()
        if not value:
            raise QuerySyntaxError(f"the field {spec.name!r} needs a value")
        if self.operator == "~":
            # A pattern is a mistake in the query, not in a record, so it is refused here:
            # an empty library would otherwise never notice it.
            try:
                re.compile(_folded_pattern(spec.kind, value))
            except re.error as error:
                raise QuerySyntaxError(f"{value!r} is not a valid regular expression") from error
        object.__setattr__(self, "name", spec.name)
        object.__setattr__(self, "value", value)

    def __str__(self) -> str:
        """The canonical text of this field query.

        Returns
        -------
        str
            The canonical name, a colon, the operator and the value, quoted where the
            value would otherwise read as something else.
        """
        return f"{self.name}:{self.operator}{_printed_value(self.operator, self.value)}"


def _folded_pattern(kind: str, value: str) -> str:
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
    return fold(value.strip().rstrip("/")) if kind == _COLLECTION_KIND else fold(value)


def _canonical_children(kind: type[And | Or], children: Iterable[Query]) -> list[Query]:
    """Reduce the children of one connective to their canonical order.

    Nested connectives of the same kind are flattened, a child that appears twice is kept
    once, and the children are sorted by their printed form, so that one set of combined
    queries has one value however its children were written: ``a and b`` is ``b and a``.

    Parameters
    ----------
    kind : type
        :class:`And` or :class:`Or`; the children of that type are flattened into this
        connective.
    children : iterable of Query
        The queries written inside this connective, in the order they were given.

    Returns
    -------
    list of Query
        The distinct children, in their canonical order.
    """
    flattened: list[Query] = []
    for child in children:
        flattened.extend(child.children if isinstance(child, kind) else (child,))
    unique: list[Query] = []
    for child in flattened:
        if child not in unique:
            unique.append(child)
    return sorted(unique, key=str)


def _refuse_everything(children: Iterable[Query], message: str) -> None:
    """Refuse a connective that would swallow the query matching everything.

    Parameters
    ----------
    children : iterable of Query
        The children the connective would hold.
    message : str
        What to say, naming this connective.

    Raises
    ------
    ValueError
        If one of the children is :class:`MatchAll`.
    """
    if any(isinstance(child, MatchAll) for child in children):
        raise ValueError(message)


def _conjunction(children: Iterable[Query]) -> Query:
    """Build the canonical conjunction of some queries.

    Parameters
    ----------
    children : iterable of Query
        The queries to conjoin.

    Returns
    -------
    Query
        The one :class:`And` of the children, or the child itself when only one is left.

    Raises
    ------
    ValueError
        If nothing is left to conjoin.
    """
    parts = _canonical_children(And, children)
    if not parts:
        raise ValueError("a conjunction needs at least two queries")
    return parts[0] if len(parts) == 1 else And(children=tuple(parts))


def _disjunction(children: Iterable[Query]) -> Query:
    """Build the canonical disjunction of some queries.

    Parameters
    ----------
    children : iterable of Query
        The queries to disjoin.

    Returns
    -------
    Query
        The one :class:`Or` of the children, or the child itself when only one is left.

    Raises
    ------
    ValueError
        If nothing is left to disjoin.
    """
    parts = _canonical_children(Or, children)
    if not parts:
        raise ValueError("a disjunction needs at least two queries")
    return parts[0] if len(parts) == 1 else Or(children=tuple(parts))


def _negation(query: Query) -> Query:
    """Build the canonical negation of a query.

    Parameters
    ----------
    query : Query
        The query to negate.

    Returns
    -------
    Query
        The :class:`Not` of the query, or the query itself when it was already negated,
        because two negations cancel.
    """
    return query.child if isinstance(query, Not) else Not(child=query)


@dataclass(frozen=True, kw_only=True)
class And(Query):
    """Queries that all have to match.

    Adjacent words in the text form are conjoined, so ``smith jane`` and ``smith and jane``
    build the same value, and that value is also ``jane smith``. A reference matches when
    every child does; its rank is the closest of the children's ranks, because one exact
    hit among them is what the record is found by.

    Attributes
    ----------
    children : tuple of Query
        The queries that all have to hold, never fewer than two and never the same value
        twice. A nested :class:`And` is flattened and the children are ordered by their
        printed form, so one set of conjoined queries has one value however it was built.
    """

    children: tuple[Query, ...]

    def __post_init__(self) -> None:
        """Flatten, order and deduplicate the children, and refuse too few of them.

        Raises
        ------
        ValueError
            If fewer than two queries remain, or a child matches everything.
        """
        parts = _canonical_children(And, self.children)
        if len(parts) < 2:
            raise ValueError("a conjunction needs at least two queries")
        _refuse_everything(parts, "a conjunction cannot include the query that matches everything")
        object.__setattr__(self, "children", tuple(parts))

    def __str__(self) -> str:
        """The canonical text of this conjunction.

        Returns
        -------
        str
            The children's text, one space apart. A disjunction among the children is
            parenthesised, because ``or`` binds looser than the conjunction.
        """
        return " ".join(_written(child) for child in self.children)


def _written(child: Query) -> str:
    """Write one child of a connective so that it reads back inside that connective.

    Parameters
    ----------
    child : Query
        A child of an :class:`And` or an :class:`Or`.

    Returns
    -------
    str
        The child's text, parenthesised when it is a disjunction and so would otherwise
        reach beyond the conjunction it sits in.
    """
    text = str(child)
    return f"({text})" if isinstance(child, Or) else text


@dataclass(frozen=True, kw_only=True)
class Or(Query):
    """Queries of which at least one has to match.

    ``or`` joins the text form, so ``smith or jones`` builds one :class:`Or` of two terms.
    A reference matches when any child does, and its rank is the closest of the children
    that matched: a record is placed by one exact hit whatever else it also satisfies.

    Attributes
    ----------
    children : tuple of Query
        The queries of which at least one has to hold, never fewer than two and never the
        same value twice. A nested :class:`Or` is flattened and the children are ordered by
        their printed form, as a conjunction's are.
    """

    children: tuple[Query, ...]

    def __post_init__(self) -> None:
        """Flatten, order and deduplicate the children, and refuse too few of them.

        Raises
        ------
        ValueError
            If fewer than two queries remain, or a child matches everything.
        """
        parts = _canonical_children(Or, self.children)
        if len(parts) < 2:
            raise ValueError("a disjunction needs at least two queries")
        _refuse_everything(parts, "a disjunction cannot include the query that matches everything")
        object.__setattr__(self, "children", tuple(parts))

    def __str__(self) -> str:
        """The canonical text of this disjunction.

        Returns
        -------
        str
            The children's text, `` or `` between them. A conjunction among the children
            is parenthesised for the reader's sake, though it would read back unchanged.
        """
        parts: list[str] = []
        for child in self.children:
            text = str(child)
            parts.append(f"({text})" if isinstance(child, (And, Or)) else text)
        return " or ".join(parts)


@dataclass(frozen=True, kw_only=True)
class Not(Query):
    """A query that has to fail.

    There is one way to say no: ``not term`` and ``-term`` build this node, and the value
    holds no negative operator of its own. A reference matches when its child does not, and
    the negation itself contributes nothing to the rank — a record is placed by what it was
    found by, never by what it was not found by.

    Attributes
    ----------
    child : Query
        The query that has to fail. A negated negation never exists: it collapses to the
        query inside it.
    """

    child: Query

    def __post_init__(self) -> None:
        """Refuse a negation that would match nothing at all.

        Raises
        ------
        ValueError
            If the child matches every record, because the closed set has no node for
            "nothing" and a negation of everything would silently stand for one.
        """
        _refuse_everything(
            (self.child,), "a negation cannot take the query that matches everything"
        )

    def __str__(self) -> str:
        """The canonical text of this negation.

        Returns
        -------
        str
            ``not`` and the child's text, parenthesised where the child is a conjunction or
            a disjunction.
        """
        text = str(self.child)
        written = f"({text})" if isinstance(self.child, (And, Or)) else text
        return f"not {written}"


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
    return tuple(FieldSpec(name=name, kind=_TEXT_KIND, operators=_TEXT_OPERATORS) for name in names)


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
    return tuple(FieldSpec(name=name, kind=_NAME_KIND, operators=_TEXT_OPERATORS) for name in names)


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
    return tuple(FieldSpec(name=name, kind=_DATE_KIND, operators=_DATE_OPERATORS) for name in names)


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
        FieldSpec(name=name, kind=_NUMBER_KIND, operators=_NUMBER_OPERATORS) for name in names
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
        FieldSpec(name="title", kind=_TEXT_KIND, operators=_TEXT_OPERATORS),
        FieldSpec(
            name="container-title",
            kind=_TEXT_KIND,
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
        FieldSpec(name="page", kind=_TEXT_KIND, operators=_TEXT_OPERATORS, default_operator="=="),
        # CSL number variables the register compares as numbers.
        *_number_rows("volume", "issue", "number-of-pages"),
        # CSL name variables. A value matches on family, given, literal and joined form.
        FieldSpec(name="author", kind=_NAME_KIND, operators=_TEXT_OPERATORS, aliases=("by",)),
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
        FieldSpec(name="issued", kind=_DATE_KIND, operators=_DATE_OPERATORS, aliases=("year",)),
        *_date_rows("accessed", "available-date", "event-date", "original-date", "submitted"),
        # The model's own fields.
        FieldSpec(name="key", kind=_KEY_KIND, operators=_TEXT_OPERATORS, aliases=("citation-key",)),
        FieldSpec(name="collection", kind=_COLLECTION_KIND, operators=_COLLECTION_OPERATORS),
        FieldSpec(name="type", kind=_TYPE_KIND, operators=_TEXT_OPERATORS),
        FieldSpec(name="attachment", kind=_ATTACHMENT_KIND, operators=_TEXT_OPERATORS),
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


# The kinds of token the text form splits into. A connective is its own kind and is
# spelled the way it is written, so one name serves both.
_OPEN = "("
_CLOSE = ")"
_AND = "and"
_OR = "or"
_NOT = "not"
_WORD = "word"


@dataclass(frozen=True)
class _Chunk:
    """One run of a word, and whether it was written quoted.

    Attributes
    ----------
    text : str
        The characters, with the escapes of a quoted run already resolved.
    quoted : bool
        Whether the run sits between quotes.
    """

    text: str
    quoted: bool


@dataclass(frozen=True)
class _Token:
    """One piece of the text form, ready for the reader.

    Attributes
    ----------
    kind : str
        ``(``, ``)``, ``and``, ``or``, ``not`` or ``word``.
    parts : tuple of _Chunk
        A word's runs in the order written; empty for the other kinds.
    """

    kind: str
    parts: tuple[_Chunk, ...] = ()

    @property
    def text(self) -> str:
        """The word as written, with quoting resolved.

        Returns
        -------
        str
            The runs' characters, joined.
        """
        return "".join(part.text for part in self.parts)


def _quoted(text: str, start: int) -> tuple[str, int]:
    """Read the quoted run that opens at ``start``.

    Parameters
    ----------
    text : str
        The whole text.
    start : int
        Where the opening quote sits.

    Returns
    -------
    tuple of (str, int)
        The run's characters, with ``\\"`` and ``\\\\`` resolved, and where reading goes on.

    Raises
    ------
    QuerySyntaxError
        If the quote is never closed.
    """
    written: list[str] = []
    position = start + 1
    while position < len(text):
        char = text[position]
        if char == "\\" and position + 1 < len(text) and text[position + 1] in '"\\':
            written.append(text[position + 1])
            position += 2
            continue
        if char == '"':
            return "".join(written), position + 1
        written.append(char)
        position += 1
    raise QuerySyntaxError(f"the quote opened at column {start + 1} is never closed")


def _tokenize(text: str) -> list[_Token]:
    """Split the text form into words, grouping marks and the ``and`` connective.

    Parameters
    ----------
    text : str
        The text a caller typed.

    Returns
    -------
    list of _Token
        The tokens in the order written. A word is one token even when a quoted run inside
        it holds spaces.

    Raises
    ------
    QuerySyntaxError
        If a quote is never closed.
    """
    tokens: list[_Token] = []
    position = 0
    while position < len(text):
        char = text[position]
        if char.isspace():
            position += 1
            continue
        if char in "()":
            tokens.append(_Token(char))
            position += 1
            continue
        parts: list[_Chunk] = []
        while position < len(text):
            char = text[position]
            if char.isspace() or char in "()":
                break
            if char == '"':
                content, position = _quoted(text, position)
                parts.append(_Chunk(content, True))
                continue
            start = position
            while (
                position < len(text)
                and not text[position].isspace()
                and text[position] not in '()"'
            ):
                position += 1
            parts.append(_Chunk(text[start:position], False))
        word = _Token(_WORD, tuple(parts))
        bare = len(parts) == 1 and not parts[0].quoted
        reserved = word.text.casefold() if bare else ""
        tokens.append(_Token(reserved) if reserved in (_AND, _OR, _NOT) else word)
    return tokens


def _field_colon(parts: tuple[_Chunk, ...]) -> tuple[int, int] | None:
    """Where a word's field name ends, when the word may name a field.

    Parameters
    ----------
    parts : tuple of _Chunk
        The runs of one word, in the order written.

    Returns
    -------
    tuple of (int, int) or None
        The index of the run that holds the colon and the colon's offset in it, or
        ``None`` when no colon sits outside quotes or a quoted run opens the word.
    """
    for index, part in enumerate(parts):
        if part.quoted:
            return None
        offset = part.text.find(":")
        if offset != -1:
            return index, offset
    return None


def _split_written_value(parts: tuple[_Chunk, ...]) -> tuple[str, str]:
    """Split the runs after a field's colon into the operator and the value.

    Parameters
    ----------
    parts : tuple of _Chunk
        The runs after the colon, in the order written.

    Returns
    -------
    tuple of (str, str)
        The operator, empty when the value carries none, and the value it compares. An
        operator is only read where it is written bare, so ``\"==x\"`` is a value.
    """
    if parts and not parts[0].quoted:
        written = parts[0].text
        for candidate in _OPERATOR_PREFIXES:
            if written.startswith(candidate):
                rest = written[len(candidate) :]
                parts = ((_Chunk(rest, False),) if rest else ()) + parts[1:]
                return candidate, "".join(part.text for part in parts)
    return "", "".join(part.text for part in parts)


def _word_query(token: _Token) -> Query:
    """Build the query one word names.

    Parameters
    ----------
    token : _Token
        A word, its runs still telling quoted text from bare text.

    Returns
    -------
    Query
        A :class:`FieldQuery` when the name before the colon is in the register, and a
        :class:`Term` holding the whole word otherwise.

    Raises
    ------
    QuerySyntaxError
        If the word names a field or an operator and carries no value.
    """
    colon = _field_colon(token.parts)
    if colon is None:
        return _term(token.text)
    index, offset = colon
    name = "".join(part.text for part in token.parts[:index]) + token.parts[index].text[:offset]
    spec = field_spec(name)
    if spec is None:
        return _term(token.text)
    rest = token.parts[index].text[offset + 1 :]
    tail: tuple[_Chunk, ...] = (_Chunk(rest, False),) if rest else ()
    operator, value = _split_written_value(tail + token.parts[index + 1 :])
    if not value.strip():
        if operator:
            raise QuerySyntaxError(f"the operator {operator!r} needs a value")
        raise QuerySyntaxError(f"the field {spec.name!r} needs a value")
    return FieldQuery(name=spec.name, operator=operator, value=value)


def _term(text: str) -> Query:
    """Build the term a word that names no field stands for.

    Parameters
    ----------
    text : str
        The word, with quoting resolved.

    Returns
    -------
    Query
        A :class:`Term` holding the text.

    Raises
    ------
    QuerySyntaxError
        If nothing in the word survives the fold.
    """
    if not fold(text):
        raise QuerySyntaxError("a query word has nothing to look for")
    return Term(text=text)


def _without_leading_minus(token: _Token) -> _Token | None:
    """Drop the ``-`` a word is negated with.

    A minus that is written bare in front of a word is negation; one inside quotes is the
    character itself, so ``\"-smith\"`` stays a term that holds a hyphen.

    Parameters
    ----------
    token : _Token
        The word the parser read.

    Returns
    -------
    _Token or None
        The word that is left once one leading minus is gone, empty when the word was the
        minus alone, or ``None`` when the word does not start with a bare minus.
    """
    parts = token.parts
    if not parts or parts[0].quoted or not parts[0].text.startswith("-"):
        return None
    rest = parts[0].text[1:]
    head: tuple[_Chunk, ...] = (_Chunk(rest, False),) if rest else ()
    return _Token(_WORD, head + parts[1:])


class _Parser:
    """Reads the text form, one word, group and connective at a time.

    Attributes
    ----------
    tokens : list of _Token
        What the text split into.
    at : int
        How many tokens have been read.
    """

    def __init__(self, text: str) -> None:
        self.tokens = _tokenize(text)
        self.at = 0

    def parse(self) -> Query:
        """Read the whole text.

        Returns
        -------
        Query
            The value the text stands for.

        Raises
        ------
        QuerySyntaxError
            If a parenthesis or a connective has nothing to attach to.
        """
        if not self.tokens:
            return MATCH_ALL
        query = self._sequence(in_group=False)
        if self._peek() is not None:
            raise QuerySyntaxError("a closing parenthesis has no opening parenthesis")
        return query

    def _sequence(self, *, in_group: bool) -> Query:
        """Read a disjunction: conjunctions with ``or`` between them.

        Parameters
        ----------
        in_group : bool
            Whether a closing parenthesis ends the sequence instead of being an error.

        Returns
        -------
        Query
            The one query the sequence names, or the disjunction of them.

        Raises
        ------
        QuerySyntaxError
            If a connective has nothing to join.
        """
        items = [self._conjunction(in_group=in_group)]
        while True:
            token = self._peek()
            if token is None or token.kind != _OR:
                break
            self._take()
            following = self._peek()
            if following is None or following.kind in (_CLOSE, _OR):
                raise QuerySyntaxError("'or' needs a query after it")
            items.append(self._conjunction(in_group=in_group))
        return _disjunction(items)

    def _conjunction(self, *, in_group: bool) -> Query:
        """Read a conjunction: words and groups that all have to match.

        Parameters
        ----------
        in_group : bool
            Whether a closing parenthesis ends the conjunction instead of being an error.

        Returns
        -------
        Query
            The one query the words name, or the conjunction of them.

        Raises
        ------
        QuerySyntaxError
            If a group holds no query, a parenthesis closes nothing, or ``and`` has nothing
            to join.
        """
        items: list[Query] = []
        while True:
            token = self._peek()
            if token is None:
                break
            if token.kind == _CLOSE:
                if in_group:
                    break
                raise QuerySyntaxError("a closing parenthesis has no opening parenthesis")
            if token.kind == _OR:
                if items:
                    break
                raise QuerySyntaxError("'or' needs a query on both sides")
            if token.kind == _AND:
                raise QuerySyntaxError("'and' needs a query on both sides")
            items.append(self._unary())
            token = self._peek()
            if token is not None and token.kind == _AND:
                self._take()
                following = self._peek()
                if following is None or following.kind in (_CLOSE, _AND, _OR):
                    raise QuerySyntaxError("'and' needs a query after it")
        if not items:
            raise QuerySyntaxError("a parenthesis pair holds no query")
        return _conjunction(items)

    def _unary(self) -> Query:
        """Read one primary, with every ``not`` and leading ``-`` in front of it.

        Returns
        -------
        Query
            The primary, negated once for each ``not`` and each leading ``-`` written
            before it. Two negations cancel before the value is built.

        Raises
        ------
        QuerySyntaxError
            If a negation or a minus sign has nothing to negate.
        """
        negations = 0
        token = self._take()
        while True:
            if token.kind == _NOT:
                self._needs_a_query_after("not")
                negations += 1
                token = self._take()
                continue
            if token.kind == _WORD:
                stripped = _without_leading_minus(token)
                if stripped is not None:
                    negations += 1
                    if stripped.parts:
                        token = stripped
                        continue
                    self._needs_a_query_after("-")
                    token = self._take()
                    continue
            break
        query = self._primary(token)
        for _ in range(negations):
            query = _negation(query)
        return query

    def _needs_a_query_after(self, connective: str) -> None:
        """Refuse a connective that has nothing to reach.

        Parameters
        ----------
        connective : str
            ``not`` or ``-``, the operator whose right side is being read.

        Raises
        ------
        QuerySyntaxError
            If the next token is the end, a closing parenthesis or another connective.
        """
        following = self._peek()
        if following is None or following.kind in (_CLOSE, _AND, _OR):
            raise QuerySyntaxError(f"'{connective}' needs a query after it")

    def _primary(self, token: _Token) -> Query:
        """Read one word or one parenthesised group.

        Parameters
        ----------
        token : _Token
            The token that opens the primary, already taken from the text.

        Returns
        -------
        Query
            The word's query, or the group's inner query.

        Raises
        ------
        QuerySyntaxError
            If a parenthesis is never closed, or a connective stands where a query
            belongs.
        """
        if token.kind == _OPEN:
            inner = self._sequence(in_group=True)
            closing = self._peek()
            if closing is None or closing.kind != _CLOSE:
                raise QuerySyntaxError("a parenthesis is never closed")
            self._take()
            return inner
        if token.kind == _CLOSE:
            raise QuerySyntaxError("a closing parenthesis has no opening parenthesis")
        if token.kind in (_AND, _OR):
            raise QuerySyntaxError(f"'{token.kind}' needs a query on both sides")
        return _word_query(token)

    def _peek(self) -> _Token | None:
        return self.tokens[self.at] if self.at < len(self.tokens) else None

    def _take(self) -> _Token:
        token = self.tokens[self.at]
        self.at += 1
        return token


def parse(text: str) -> Query:
    """Read the text form of a query.

    Words are conjoined, whether they sit next to each other or an explicit ``and`` joins
    them; ``or`` disjoins and binds looser than the conjunction it joins, so ``a b or c`` is
    ``(a and b) or c``; ``not`` and a leading ``-`` negate the primary they stand in front
    of; and parentheses group whatever they hold. A word is a field query when the name
    before its colon is in the register, so ``Nature: a review`` stays text and only
    ``author:smith`` names a field. A quoted run holds spaces and turns ``\\"`` and ``\\\\``
    into the characters they escape.

    Parameters
    ----------
    text : str
        The text a caller typed. Empty text, or text of whitespace only, is the query that
        matches every record.

    Returns
    -------
    Query
        The value the text stands for, which :func:`str` writes back as canonical text.

    Raises
    ------
    QuerySyntaxError
        If the text does not form a query: a quote or a parenthesis is left open, a
        connective or a negation has a query on one side only, a parenthesis pair holds
        nothing, or a field name or operator is followed by nothing.
    """
    return _Parser(text).parse()


def search_text(reference: Reference) -> str:
    """The folded text a record contributes to a search.

    Parameters
    ----------
    reference : Reference
        The record to describe.

    Returns
    -------
    str
        The folded text: every field the register names, in the spellings its kind
        carries, folded and joined with one space each.
    """
    return " ".join(text for _, text in _field_parts(reference) if text)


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
        exact = group == _IDENTITY and kind == _EQUALITY
        # Only an equality names the record; a key or an identifier the word merely occurs
        # in is other text, so a title that equals the word still leads.
        placed = group if exact or group != _IDENTITY else _OTHER
        candidate = (0 if exact else 1, placed, kind)
        if best is None or candidate < best:
            best = candidate
    if best is None and needle in _joined_term_text(reference):
        # A term can span two parts that the joined text puts together.
        best = (1, _OTHER, _CONTAINMENT)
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
    closeness = _closeness(reference, spec, query.operator, query.value)
    if closeness is None:
        return None
    group = _group_of(spec)
    exact = group == _IDENTITY and closeness == _EQUALITY
    placed = group if exact or group != _IDENTITY else _OTHER
    return (0 if exact else 1, placed, closeness)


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
    if spec.kind == _KEY_KIND or spec.name in ("DOI", "ISBN"):
        return _IDENTITY
    if spec.name == "title":
        return _TITLE
    if spec.kind == _NAME_KIND:
        return _NAME
    return _OTHER


def _closeness(reference: Reference, spec: FieldSpec, operator: str, value: str) -> int | None:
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
        :data:`_EQUALITY`, :data:`_PREFIX`, :data:`_CONTAINMENT`, or ``None`` for no match.
    """
    if not operator and spec.default_operator:
        operator = spec.default_operator
    if spec.kind == _COLLECTION_KIND:
        return _collection_closeness(reference.collections, operator, value)
    if spec.kind == _DATE_KIND:
        return _date_closeness(reference.fields.get(spec.name), operator, value)
    atoms = _field_atoms(reference, spec)
    if spec.kind == _NUMBER_KIND:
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
        The closest :data:`_EQUALITY`, :data:`_PREFIX` or :data:`_CONTAINMENT`, or
        ``None`` for no hit.
    """
    best: int | None = None
    for atom in atoms:
        closeness = _text_closeness(value, operator, atom)
        if closeness is not None and (best is None or closeness < best):
            best = closeness
            if best == _EQUALITY:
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
            return _EQUALITY
        if not operator and wanted in haystack:
            return _CONTAINMENT
        return None
    if operator == "^":
        return _PREFIX if haystack.startswith(wanted) else None
    if operator == "~":
        # The pattern was compiled when the field query was built.
        return _CONTAINMENT if re.search(wanted, haystack) else None
    if operator in _ORDERING:
        return _CONTAINMENT if _ORDERING[operator](haystack, wanted) else None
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
                closeness = _EQUALITY if actual == wanted else None
            else:
                closeness = _text_closeness(value, operator, atom)
        elif operator in _ORDERING:
            if wanted is not None and actual is not None:
                hit = _ORDERING[operator](actual, wanted)
            else:
                hit = _ORDERING[operator](fold(atom), fold(value))
            closeness = _CONTAINMENT if hit else None
        else:
            closeness = _text_closeness(value, operator, atom)
        if closeness is not None and (best is None or closeness < best):
            best = closeness
            if best == _EQUALITY:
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
            closeness = _EQUALITY if truncated == wanted else None
        elif operator in _ORDERING:
            hit = _ORDERING[operator](truncated, wanted)
            closeness = _CONTAINMENT if hit else None
        else:
            closeness = None
        if closeness is not None and (best is None or closeness < best):
            best = closeness
            if best == _EQUALITY:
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
                closeness = _EQUALITY
            elif haystack.startswith(beneath):
                closeness = _PREFIX
            else:
                closeness = None
        elif operator == "==":
            closeness = _EQUALITY if haystack == wanted else None
        elif operator == "~":
            # The pattern was compiled when the field query was built.
            closeness = _CONTAINMENT if re.search(wanted, haystack) else None
        else:
            closeness = None
        if closeness is not None and (best is None or closeness < best):
            best = closeness
            if best == _EQUALITY:
                break
    return best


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
    if spec.kind == _KEY_KIND:
        yield from reference.all_keys()
    elif spec.kind == _TYPE_KIND:
        yield reference.type
    elif spec.kind == _COLLECTION_KIND:
        yield from reference.collections
    elif spec.kind == _ATTACHMENT_KIND:
        for attachment in reference.attachments:
            if not attachment.path:
                continue
            yield attachment.path
            name = PurePosixPath(attachment.path).name
            if name != attachment.path:
                yield name
    elif spec.kind == _NAME_KIND:
        yield from _name_forms(reference.fields.get(spec.name))
    elif spec.kind == _DATE_KIND:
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


def _field_parts(reference: Reference) -> Iterator[tuple[int, str]]:
    """Every folded piece of text the register names, with the kind of text it is.

    This is what a record contributes to a search: every field the register names, in the
    spellings its kind carries, so that naming a field in a query can narrow against it.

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
        yield from _spec_parts(reference, spec)
    yield from _identifier_parts(reference)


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
    return spec.name == "title" or spec.kind in (_KEY_KIND, _NAME_KIND)


def _spec_parts(reference: Reference, spec: FieldSpec) -> Iterator[tuple[int, str]]:
    """One register row's folded values, each with the kind of text it is."""
    group = _group_of(spec)
    for atom in _field_atoms(reference, spec):
        folded = fold(atom)
        if folded:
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
