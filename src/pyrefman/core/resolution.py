"""Turning an identifier into fields, and saying so when that fails."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from .model import MODEL_OWNED, RESERVED
from .payload import FieldPayload

if TYPE_CHECKING:
    from ..plugins import Registry
    from ..ports import Resolver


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
        return _parse(text, _kinds(registry))


def _parse(text: str, kinds: Iterable[IdentifierKind]) -> Identifier | None:
    """Read one identifier with the kinds already in hand, in the order given."""
    text = text.strip()
    for kind in kinds:
        for pattern in kind.patterns:
            match = pattern.fullmatch(text)
            if match is None:
                continue
            value = _canonical(kind, match.group(0))
            if value is not None:
                return Identifier(scheme=kind.scheme, value=value)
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


def _provided_schemes(kinds: Mapping[str, Any]) -> str:
    """Say what the installation recognises, for an error a caller can act on."""
    if not kinds:
        return "this installation provides no identifier scheme"
    return f"this installation provides the schemes {', '.join(sorted(kinds))}"


def _named_scheme(identifier: str) -> str | None:
    """The scheme a caller spelled before a colon, when there is one.

    Reading a prefix is not deciding what a value of that scheme looks like — the
    installed kind does that — so this only lets a refusal say ``invalid isbn``
    rather than ``unknown`` once the owning kind has turned the value down.

    Parameters
    ----------
    identifier : str
        Whatever the caller typed: prefixed, pasted as a URL, or bare.

    Returns
    -------
    str or None
        The lowercase word before the first colon, or ``None`` when the value
        carries no prefix.
    """
    prefix, separator, _ = identifier.strip().partition(":")
    if not separator or not prefix or not prefix.replace("-", "").isalnum():
        return None
    return prefix.casefold()


def resolve(
    identifier: str,
    *,
    kinds: Mapping[str, IdentifierKind],
    resolvers: Sequence[Resolver],
) -> ResolutionReport:
    """Ask the installed resolvers for one identifier, best candidate first.

    A resolver answers a scheme, so the candidates are the resolvers that claim the
    scheme the identifier was read as. Lower ``priority`` wins and an absent one counts
    as ``0``; the order given breaks ties. A candidate that raises, reports an error,
    returns something other than a mapping or returns no fields is passed over, and
    the reason is kept until a later candidate answers or every one has failed.

    Parameters
    ----------
    identifier : str
        Whatever the caller typed: prefixed, pasted as a URL, or bare. A bare value is
        read with ``kinds``; a prefix is read as the caller's claim about the scheme.
    kinds : mapping of str to IdentifierKind
        The identifier kinds installed, keyed by scheme, in registry order.
    resolvers : sequence of Resolver
        The resolvers installed, in registry order. Order does not decide the winner
        except when priorities tie.

    Returns
    -------
    ResolutionReport
        The fields of the first candidate that answered, cleaned of what the model owns,
        with the resolver's name as ``source`` and a note for every field it had to
        ignore. When nobody answers, ``error`` says why: an unknown or invalid
        identifier, a scheme no resolver claims, or the last candidate's failure.

    Notes
    -----
    Only a candidate that answered contributes notes: the failures tried before it are
    not part of the result. A ``custom`` payload from a resolver is read as our own
    block, so its keys are stored under ``custom.refman`` — except the model-owned
    ones, which are ignored and named in a note. ``type`` survives field cleaning: the
    model owns the slot, but a resolver is allowed to say what kind of work it found.
    """
    parsed = _parse(identifier, kinds.values())
    if parsed is not None:
        scheme, value = parsed.scheme, parsed.value
    else:
        # No installed kind claims the value. A prefix naming one of them means the
        # kind refused it, and that refusal is the answer; anything else is a value
        # this installation cannot recognise at all.
        named = _named_scheme(identifier)
        if named is None or named not in kinds:
            return ResolutionReport(
                identifier=identifier,
                scheme=named or "unknown",
                error=(f"unknown identifier {identifier!r}: {_provided_schemes(kinds)}"),
            )
        return ResolutionReport(
            identifier=identifier,
            scheme=named,
            error=f"invalid {named} identifier {identifier!r}",
        )

    notes: list[str] = []

    def failed(reason: str) -> ResolutionReport:
        return ResolutionReport(
            identifier=identifier, scheme=scheme, notes=tuple(notes), error=reason
        )

    candidates = [resolver for resolver in resolvers if scheme in resolver.schemes]
    # Lower wins, and an absent priority means 0. The sort is stable, so equal
    # priorities keep the order the resolvers arrived in.
    candidates.sort(key=lambda resolver: int(getattr(resolver, "priority", 0)))
    if not candidates:
        reason = f"no resolver claims the scheme {scheme!r}"
        if scheme not in kinds:
            reason += f"; {_provided_schemes(kinds)}"
        return failed(reason)

    error: str | None = None
    for resolver in candidates:
        try:
            fields, failure = resolver.resolve(value)
        except Exception as raised:  # noqa: BLE001 - a plugin must not break add()
            error = f"{resolver.name} raised {raised}"
            continue
        if failure is not None:
            error = failure
            continue
        if fields is not None and not isinstance(fields, dict):
            error = f"{resolver.name} returned {type(fields).__name__}, not fields"
            continue
        if not fields:
            continue

        fields = dict(fields)
        custom = fields.pop("custom", None)
        extras: dict[str, Any] = {}
        if isinstance(custom, dict):
            # A resolver's custom payload *is* our block, not a CSL block: the keys
            # arrive already meant for custom.refman.
            extras = {name: value for name, value in custom.items() if name not in MODEL_OWNED}
            ignored = sorted(set(custom) & MODEL_OWNED)
            if ignored:
                notes.append(
                    f"{resolver.name}: {', '.join(ignored)} belong to the model and were ignored"
                )
        dropped = sorted(((set(fields) & RESERVED) - {"type"}) | (set(fields) & MODEL_OWNED))
        if dropped:
            notes.append(
                f"{resolver.name}: {', '.join(dropped)} is set by the library and was ignored"
            )
        return ResolutionReport(
            identifier=identifier,
            scheme=scheme,
            source=resolver.name,
            fields={
                name: field_value
                for name, field_value in fields.items()
                if (name == "type" or name not in RESERVED) and name not in MODEL_OWNED
            },
            custom=extras,
            notes=tuple(notes),
        )

    return failed(error or f"no resolver returned fields for {value!r}")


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
