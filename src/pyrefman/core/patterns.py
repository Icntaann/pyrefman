"""Names come from a pattern: a format string or a callable (ADR-0005)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


class PatternError(ValueError):
    """A pattern that cannot produce a name."""


def render(pattern: str | Callable[..., str], /, **fields: Any) -> str:
    """Resolve a pattern with the fields a site has to offer.

    A format string is rendered against exactly those fields — never against the caller's
    namespace — so a template cannot reach attributes it was not given. A callable is
    called with the same fields as keywords.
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


class _Fields(dict[str, Any]):
    """Missing fields are an error, not an empty string."""

    def __missing__(self, key: str) -> str:
        raise KeyError(key)
