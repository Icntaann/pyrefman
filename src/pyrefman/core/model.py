"""The Reference: identity, citation key and CSL fields."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any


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
    attachments: list[dict[str, Any]] = field(default_factory=list)
    provenance: dict[str, dict[str, str]] = field(default_factory=dict)

    @classmethod
    def create(
        cls, *, type: str, citation_key: str, fields: dict[str, Any], source: str = "manual"
    ) -> Reference:
        reference = cls(
            id=str(uuid.uuid4()), type=type, citation_key=citation_key, fields=dict(fields)
        )
        for name in fields:
            reference.provenance[name] = {"source": source}
        return reference

    # --- CSL serialisation ---------------------------------------------------
    def to_csl(self) -> dict[str, Any]:
        document: dict[str, Any] = {
            "id": self.id,
            "type": self.type,
            "citation-key": self.citation_key,
        }
        document.update(self.fields)
        document["custom"] = {
            "refman": {
                "aliases": self.aliases,
                "attachments": self.attachments,
                "provenance": self.provenance,
            }
        }
        return document

    @classmethod
    def from_csl(cls, document: dict[str, Any]) -> Reference:
        custom = (document.get("custom") or {}).get("refman", {})
        skip = {"id", "type", "citation-key", "custom"}
        return cls(
            id=str(document["id"]),
            type=str(document["type"]),
            citation_key=str(document.get("citation-key", "")),
            fields={name: value for name, value in document.items() if name not in skip},
            aliases=list(custom.get("aliases", [])),
            attachments=list(custom.get("attachments", [])),
            provenance=dict(custom.get("provenance", {})),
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
