"""Names come from a pattern: a format string or a callable (ADR-0005)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .model import Reference

#: A format string over shared raw fields, or a callable: layout and attachment callables
#: take the fields as keywords, while a key_pattern callable takes (reference, taken).
Pattern = str | Callable[..., str]


class PatternError(ValueError):
    """A pattern that cannot produce a name.

    Raised at the site that renders the pattern, naming the field that was missing or
    the argument the callable refused. A pattern that silently produced a wrong name
    would be found much later, in a directory listing.

    Notes
    -----
    Subclasses :class:`ValueError`, so a caller that catches ``ValueError`` around a
    user-supplied name still works.
    """


def render(pattern: Pattern, /, **fields: Any) -> str:
    """Resolve a pattern with the fields a site has to offer.

    A format string is rendered against exactly those fields, never against the
    caller's namespace, so a template cannot reach attributes it was not given. A
    callable is called with the same fields as keywords.

    Parameters
    ----------
    pattern : Pattern
        A format string such as ``"{key}/{year}"``, or a callable taking the same
        fields as keyword arguments. Positional-only: the field names are the keyword
        arguments, so one of them may legitimately be called ``pattern``.
    **fields : Any
        What the site can offer, by the names the pattern uses.

    Returns
    -------
    str
        The rendered name.

    Raises
    ------
    PatternError
        If the pattern uses a field that was not passed, is malformed, or the callable
        does not accept the fields it was given.
    """
    if callable(pattern):
        try:
            return str(pattern(**fields))
        except TypeError as error:
            raise PatternError(f"{pattern!r} did not accept {sorted(fields)}: {error}") from error

    try:
        return pattern.format_map(_Fields(fields))
    except KeyError as error:
        raise PatternError(
            f"pattern {pattern!r} uses {error.args[0]!r}; available: {', '.join(sorted(fields))}"
        ) from error
    except (ValueError, IndexError) as error:
        raise PatternError(f"pattern {pattern!r} is malformed: {error}") from error


def _reference_fields(reference: Reference) -> dict[str, str]:
    """The raw fields every pattern site shares, with missing values empty."""
    authors = reference.fields.get("author")
    first = authors[0] if isinstance(authors, (list, tuple)) and authors else None
    if isinstance(first, dict):
        given = str(first.get("given") or "")
        family = str(first.get("family") or first.get("literal") or "")
    else:
        given = ""
        family = ""
    return {
        "id": reference.id.replace("-", "")[:16],
        "given": given,
        "family": family,
        "year": reference.year,
        "key": reference.citation_key,
        "type": reference.type,
    }


class _Fields(dict[str, Any]):
    """Missing fields are an error, not an empty string."""

    def __missing__(self, key: str) -> str:
        raise KeyError(key)
