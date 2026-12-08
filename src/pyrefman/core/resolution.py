"""Turning an identifier into fields, and saying so when that fails."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .payload import FieldPayload

if TYPE_CHECKING:
    from ..plugins import Registry


@dataclass(frozen=True, kw_only=True)
class IdentifierKind:
    """The form of one identifier scheme, provided by the plugin that owns it.

    Parameters
    ----------
    scheme : str
        The scheme this kind owns, such as ``"doi"``. One plugin owns one scheme;
        the registry refuses a second registration for the same name.
    patterns : tuple of re.Pattern
        Expressions that find a value of this scheme. A candidate is the whole
        stripped text for :meth:`Identifier.parse`, and every non-overlapping match
        for :func:`find_identifiers`.
    validate : callable
        ``validate(candidate) -> str or None``: the canonical form when the candidate
        is this scheme, ``None`` when it is not. Raising is also a refusal, so a
        plugin's checksum may raise instead of answering.

    Notes
    -----
    A kind is a value, not a contract: nothing inherits from it, and a plugin hands
    the registry an instance built from these three parts (ADR-0012).
    """

    scheme: str
    patterns: tuple[re.Pattern[str], ...]
    validate: Callable[[str], str | None]


@dataclass(frozen=True, kw_only=True)
class Identifier:
    """A value that names a work outside the library.

    Attributes
    ----------
    scheme : str
        The scheme of the kind that recognised it, such as ``"arxiv"``.
    value : str
        The canonical form the kind's validator returned. A caller may store it as
        the identity of the work; two spellings of one identifier share it.
    """

    scheme: str
    value: str

    @classmethod
    def parse(cls, text: str, *, registry: Registry | None = None) -> Identifier | None:
        """Read one identifier with the kinds the installation provides.

        Parameters
        ----------
        text : str
            The whole value, as the caller wrote it: prefixed, pasted as a URL or
            bare. Surrounding whitespace is ignored.
        registry : Registry, optional
            Where the registered kinds come from. Defaults to the registry built
            from the installed distributions.

        Returns
        -------
        Identifier or None
            The scheme and canonical form of the first kind whose pattern matches
            the whole value and whose validator accepts it. ``None`` when no
            installed kind claims it, however much it looks like an identifier.
        """
        kinds = _kinds(registry)
        text = text.strip()
        for kind in kinds:
            for pattern in kind.patterns:
                match = pattern.fullmatch(text)
                if match is None:
                    continue
                value = _canonical(kind, match.group(0))
                if value is not None:
                    return cls(scheme=kind.scheme, value=value)
        return None


def _kinds(registry: Registry | None) -> list[IdentifierKind]:
    """The registered kinds, discovered when no registry was handed in."""
    if registry is None:
        from ..plugins import default_registry

        registry = default_registry()
    return list(registry.of("identifiers").values())


def find_identifiers(text: str, *, registry: Registry | None = None) -> list[Identifier]:
    """Find every identifier the installed kinds recognise in a text.

    Parameters
    ----------
    text : str
        Any text: a citation, a PDF's first page, a list of links.
    registry : Registry, optional
        Where the registered kinds come from. Defaults to the registry built from
        the installed distributions.

    Returns
    -------
    list of Identifier
        One value per accepted match, in the order the matches appear in ``text``.
        When two patterns overlap, the longer match wins and the shorter one is not
        reported twice; a validator that refuses removes its candidate entirely.
    """
    matches: list[tuple[int, int, Identifier]] = []
    for kind in _kinds(registry):
        for pattern in kind.patterns:
            for match in pattern.finditer(text):
                value = _canonical(kind, match.group(0))
                if value is not None:
                    matches.append(
                        (
                            match.start(),
                            match.end(),
                            Identifier(scheme=kind.scheme, value=value),
                        )
                    )
    matches.sort(key=lambda match: (match[0], -match[1]))
    found: list[Identifier] = []
    seen: set[tuple[int, int]] = set()
    cursor = 0
    for start, end, identifier in matches:
        if start < cursor or (start, end) in seen:
            continue
        seen.add((start, end))
        found.append(identifier)
        cursor = end
    return found


def _canonical(kind: IdentifierKind, candidate: str) -> str | None:
    """Ask one kind to canonicalise a candidate; a refusal is not an error."""
    try:
        value = kind.validate(candidate)
    except Exception:  # noqa: BLE001 - a broken kind must not stop the scan
        return None
    return value or None


@dataclass(frozen=True, kw_only=True)
class ResolutionReport(FieldPayload):
    """What happened when an identifier was looked up.

    Attributes
    ----------
    identifier : str
        The value that was looked up, as the caller wrote it.
    scheme : str
        The scheme the value was read as: the one an installed kind recognised, or
        the one the caller's prefix named. ``"unknown"`` when neither applies.
    notes : tuple of str
        Anything the resolver returned that could not be honoured, said out loud.
    error : str or None
        Why the lookup failed, when it did. A resolver reports failure instead of
        raising, because an unresolvable identifier is normal.
    """

    identifier: str
    scheme: str
    #: Anything the resolver returned that could not be honoured, said out loud.
    notes: tuple[str, ...] = ()
    error: str | None = None

    @property
    def ok(self) -> bool:
        """Whether the lookup produced something to store.

        Returns
        -------
        bool
            No error and at least one field. A resolver that answered with an empty
            dict counts as a failure: there is nothing to write.
        """
        return self.error is None and bool(self.fields)
