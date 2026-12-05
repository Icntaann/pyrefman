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

    ``doi:10.1234/x``, ``https://doi.org/10.1234/x`` and ``10.1234/x`` all mean the
    same thing; a resolver only ever sees the bare value.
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
    """What happened when an identifier was looked up."""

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
        return self.error is None and bool(self.fields)
