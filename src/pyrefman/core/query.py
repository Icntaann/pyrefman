"""What a query is, and the text form it is written in.

A :class:`Query` is a value: an immutable node that can be written down, compared and
combined (ADR-0019). A bare word is a :class:`Term`, which asks whether its text occurs in
what makes a reference recognisable; a :class:`FieldQuery` names a field the register knows.
``parse`` reads the text form into the value and ``str`` writes it back, so the two are
inverse. The register itself lives in :mod:`pyrefman.core.fields`, what matches and in which
order in :mod:`pyrefman.core.ranking`, and the one fold in :mod:`pyrefman.core.fold`.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from .fields import field_spec, folded_pattern
from .fold import fold

# The operators a value may start with, longest first so ``<=`` wins over ``<``. The empty
# operator is the default comparison, which each kind defines for itself.
_OPERATOR_PREFIXES = ("==", ">=", "<=", "^", "~", ">", "<")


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
                re.compile(folded_pattern(spec.kind, value))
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
