"""Turning an identifier into fields, and saying so when that fails."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

_DOI = re.compile(r"^10\.\d{4,9}/\S+$")
_ARXIV = re.compile(r"^(\d{4}\.\d{4,5}|[a-z-]+/\d{7})(v\d+)?$", re.IGNORECASE)
_PREFIX = re.compile(r"^([a-z]+):(.+)$", re.IGNORECASE)

#: Schemes an identifier prefix may name. A resolver claims one or more of these.
SCHEMES = ("doi", "arxiv", "isbn")


def classify(identifier: str) -> tuple[str, str]:
    """Guess the scheme of an identifier and return ``(scheme, bare_value)``.

    ``doi:10.1234/x``, ``https://doi.org/10.1234/x`` and ``10.1234/x`` all mean the same
    thing; a resolver only ever sees the bare value.

    Parameters
    ----------
    identifier : str
        Whatever the caller typed: prefixed, pasted as a URL, or bare.

    Returns
    -------
    scheme : str
        One of :data:`SCHEMES`, or ``"unknown"`` when nothing recognised the shape.
    value : str
        The identifier with its prefix or URL removed.

    Notes
    -----
    Reading a prefix is not validating the value: a wrong DOI still resolves to
    ``"doi"``, and the resolver is the one that reports it as unresolvable.
    """
    value = identifier.strip()
    lowered = value.lower()

    for prefix in ("https://doi.org/", "http://dx.doi.org/"):
        if lowered.startswith(prefix):
            return "doi", value[len(prefix) :].strip()

    prefixed = _PREFIX.match(value)
    if prefixed is not None:
        scheme = prefixed.group(1).lower()
        bare = prefixed.group(2).strip()
        if scheme in SCHEMES:
            return scheme, bare
        return "unknown", bare

    if _DOI.match(value):
        return "doi", value
    if _ARXIV.match(value):
        return "arxiv", value
    return "unknown", value


@dataclass
class ResolutionReport:
    """What happened when an identifier was looked up.

    Attributes
    ----------
    identifier : str
        The bare value that was looked up.
    scheme : str
        What :func:`classify` decided it was.
    source : str or None
        The name of the resolver that answered, for the provenance of the fields.
    fields : dict
        The CSL fields it returned. Empty on failure.
    custom : dict
        Slots the resolver wants kept besides CSL fields — an arXiv id, for instance,
        which CSL has no field for. Stored under ``custom.refman``.
    notes : list of str
        Anything the resolver returned that could not be honoured, said out loud.
    error : str or None
        Why the lookup failed, when it did. A resolver reports failure instead of
        raising, because an unresolvable identifier is normal.
    """

    identifier: str
    scheme: str
    source: str | None = None
    fields: dict[str, Any] = field(default_factory=dict)
    #: Slots the resolver wants kept besides CSL fields — an arXiv id, for instance,
    #: which CSL has no field for. Stored under ``custom.refman``.
    custom: dict[str, Any] = field(default_factory=dict)
    #: Anything the resolver returned that could not be honoured, said out loud.
    notes: list[str] = field(default_factory=list)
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
