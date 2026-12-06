"""The Reference: identity, citation key and CSL fields."""

from __future__ import annotations

import re
import uuid
from dataclasses import asdict, dataclass, field, replace
from datetime import UTC, datetime
from typing import Any

#: Names a caller may not smuggle in through ``fields``: they carry meaning the
#: model owns, and a record written with forged values would not reload truthfully.
RESERVED = frozenset({"id", "type", "citation-key", "custom"})

#: Keys inside ``custom.refman`` that belong to the model; a plugin may not set them.
MODEL_OWNED = frozenset({"aliases", "attachments", "provenance"})

#: A citation key becomes a directory name, so it must not carry separators or
#: traversal. Kept narrow on purpose: BibTeX keys are letters, digits and ``:.-_``.
KEY_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")


def validate_key(key: str) -> str:
    """Reject a citation key that could escape the library as a path."""
    if not KEY_PATTERN.match(key):
        raise ValueError(
            f"invalid citation key {key!r}: letters, digits, '.', ':', '-' and '_' only"
        )
    return key


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


@dataclass(frozen=True)
class Attachment:
    """A file belonging to a reference. Not the reference itself.

    ``managed`` says whether the library copied the file into itself. Only a managed file
    may be moved by ``organize()`` or removed by ``delete()``; an unmanaged one is somebody
    else's file that the record merely points at.
    """

    path: str
    sha256: str
    added: str
    source: str = "manual"
    managed: bool = False

    @classmethod
    def from_dict(cls, document: dict[str, Any]) -> Attachment:
        """Read an attachment without insisting on an exact key set.

        A record shared with another tool may carry fields we do not know, or lack one
        we expect. Refusing it would cost the whole reference; filling in a blank costs
        an incomplete attachment.
        """
        return cls(
            path=str(document.get("path", "")),
            sha256=str(document.get("sha256", "")),
            added=str(document.get("added", "")),
            source=str(document.get("source", "manual")),
            managed=bool(document.get("managed", False)),
        )


@dataclass
class Reference:
    """A single bibliographic work.

    ``id`` is the identity and never changes. ``citation_key`` is the human-readable
    alias and may change later, which is why they are separate fields.
    """

    id: str
    type: str
    citation_key: str
    fields: dict[str, Any] = field(default_factory=dict)
    aliases: list[str] = field(default_factory=list)
    attachments: list[Attachment] = field(default_factory=list)
    provenance: dict[str, dict[str, str]] = field(default_factory=dict)
    #: Everything other tools left under ``custom`` that is not ours. Kept so a
    #: rewrite stays lossless for records shared with other applications.
    foreign_custom: dict[str, Any] = field(default_factory=dict)
    #: Our own extra slots under ``custom.refman`` — identifiers CSL has no field for, and
    #: whatever a resolver wants remembered. Model-owned keys always win over these.
    refman_extra: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def create(
        cls,
        *,
        type: str,
        citation_key: str,
        fields: dict[str, Any],
        source: str = "manual",
        field_sources: dict[str, str] | None = None,
    ) -> Reference:
        accepted = {name: value for name, value in fields.items() if name not in RESERVED}
        reference = cls(id=str(uuid.uuid4()), type=type, citation_key=citation_key, fields=accepted)
        overrides = field_sources or {}
        for name in accepted:
            reference.provenance[name] = {"source": overrides.get(name, source), "at": now()}
        return reference

    def identifiers(self) -> list[tuple[str, str]]:
        """Every identifier this reference carries, CSL fields and our extras alike."""
        found: list[tuple[str, str]] = []
        for name in ("DOI", "ISBN", "arXiv"):
            value = self.fields.get(name)
            if isinstance(value, str) and value.strip():
                found.append((name, value.strip().lower()))
        extra = self.refman_extra.get("identifiers")
        if isinstance(extra, dict):
            for name, value in extra.items():
                if isinstance(value, str) and value.strip():
                    found.append((str(name), value.strip().lower()))
        return found

    # --- keys ----------------------------------------------------------------
    def all_keys(self) -> list[str]:
        """The current citation key followed by every alias."""
        return [self.citation_key, *self.aliases]

    def with_key(self, new_key: str) -> Reference:
        """A copy carrying ``new_key``, with the previous key kept as an alias.

        Returns a new object rather than mutating: the caller can write the record
        before the index learns about it, so a failed write leaves the index stale
        instead of the data.
        """
        validate_key(new_key)
        if new_key == self.citation_key:
            return replace(self, aliases=list(self.aliases))
        aliases = [alias for alias in self.aliases if alias != new_key]
        if self.citation_key:
            aliases.append(self.citation_key)
        return replace(self, citation_key=new_key, aliases=aliases)

    # --- CSL serialisation ---------------------------------------------------
    def to_csl(self) -> dict[str, Any]:
        document: dict[str, Any] = dict(self.fields)
        # Written last, so a field of the same name can never shadow the identity.
        document["id"] = self.id
        document["type"] = self.type
        document["citation-key"] = self.citation_key
        custom = dict(self.foreign_custom)
        ours = dict(self.refman_extra)
        # Written last, so the model's own bookkeeping cannot be forged by a plugin.
        ours.update(
            {
                "aliases": self.aliases,
                "attachments": [asdict(attachment) for attachment in self.attachments],
                "provenance": self.provenance,
            }
        )
        custom["refman"] = ours
        document["custom"] = custom
        return document

    @classmethod
    def from_csl(cls, document: dict[str, Any]) -> Reference:
        custom = dict(document.get("custom") or {})
        ours = dict(custom.pop("refman", {}))
        extra = {name: value for name, value in ours.items() if name not in MODEL_OWNED}
        return cls(
            id=str(document["id"]),
            type=str(document["type"]),
            citation_key=str(document.get("citation-key", "")),
            fields={name: value for name, value in document.items() if name not in RESERVED},
            aliases=list(ours.get("aliases", [])),
            attachments=[
                Attachment.from_dict(attachment) for attachment in ours.get("attachments", [])
            ],
            provenance=dict(ours.get("provenance", {})),
            foreign_custom=custom,
            refman_extra=extra,
        )

    # --- convenience ---------------------------------------------------------
    @property
    def title(self) -> str:
        return str(self.fields.get("title", ""))

    @property
    def year(self) -> str:
        parts = (self.fields.get("issued") or {}).get("date-parts") or [[]]
        first = parts[0][0] if parts and parts[0] else None
        return str(first) if first else ""

    def authors(self) -> list[str]:
        names = []
        for name in self.fields.get("author") or []:
            if isinstance(name, dict):
                names.append(str(name.get("family") or name.get("literal") or ""))
        return [name for name in names if name]

    def matches(self, query: str) -> bool:
        """Whether the query occurs in the title, a key or an author name."""
        needle = query.lower()
        return (
            needle in self.title.lower()
            or any(needle in key.lower() for key in self.all_keys())
            or any(needle in author.lower() for author in self.authors())
        )
