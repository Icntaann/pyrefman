"""PROTOTYPE — domain model for pyrefman.

Answers one question: does a Reference model with UUID identity, citation key as alias and
per-field provenance carry the merge cases without callers knowing field details? Not meant
as production code.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class Attachment:
    path: str
    sha256: str
    added: str
    source: str = "manual"


@dataclass
class Reference:
    """A work. id = identity, citation_key = human-readable alias."""

    id: str
    type: str
    citation_key: str
    fields: dict[str, Any] = field(default_factory=dict)
    aliases: list[str] = field(default_factory=list)
    attachments: list[Attachment] = field(default_factory=list)
    provenance: dict[str, dict[str, str]] = field(default_factory=dict)

    @classmethod
    def create(
        cls,
        csl_type: str,
        citation_key: str,
        fields: dict[str, Any],
        source: str = "manual",
    ) -> "Reference":
        ref = cls(id=str(uuid.uuid4()), type=csl_type, citation_key=citation_key, fields=dict(fields))
        for name in fields:
            ref.provenance[name] = {"source": source, "at": now()}
        return ref

    # --- CSL serialisation ---------------------------------------------------
    def to_csl(self) -> dict[str, Any]:
        doc: dict[str, Any] = {
            "id": self.id,
            "type": self.type,
            "citation-key": self.citation_key,
        }
        doc.update(self.fields)
        doc["custom"] = {
            "refman": {
                "aliases": self.aliases,
                "attachments": [a.__dict__ for a in self.attachments],
                "provenance": self.provenance,
            }
        }
        return doc

    @classmethod
    def from_csl(cls, doc: dict[str, Any]) -> "Reference":
        custom = (doc.get("custom") or {}).get("refman", {})
        skip = {"id", "type", "citation-key", "custom"}
        return cls(
            id=str(doc["id"]),
            type=doc["type"],
            citation_key=doc.get("citation-key", ""),
            fields={k: v for k, v in doc.items() if k not in skip},
            aliases=list(custom.get("aliases", [])),
            attachments=[Attachment(**a) for a in custom.get("attachments", [])],
            provenance=dict(custom.get("provenance", {})),
        )

    # --- convenience for demo and API ---------------------------------------
    @property
    def title(self) -> str:
        return str(self.fields.get("title", "(untitled)"))

    @property
    def year(self) -> str:
        parts = (self.fields.get("issued") or {}).get("date-parts") or [[None]]
        first = parts[0][0] if parts and parts[0] else None
        return str(first) if first else "n.d."

    def authors(self) -> list[str]:
        out = []
        for name in self.fields.get("author") or []:
            if isinstance(name, dict):
                out.append(name.get("family") or name.get("literal") or "")
        return [a for a in out if a]

    def summary(self) -> str:
        return f"{self.citation_key}: {', '.join(self.authors()) or '?'} ({self.year}) – {self.title}"

    def rename(self, new_key: str) -> None:
        """Change the key, keep the old one as an alias — identity survives."""
        if new_key == self.citation_key:
            return
        if self.citation_key and self.citation_key not in self.aliases:
            self.aliases.append(self.citation_key)
        self.citation_key = new_key

    def describe(self) -> str:
        """Full state, as the prototype prints after every action."""
        lines = [
            f"  id        {self.id}",
            f"  key       {self.citation_key}"
            + (f"   aliases: {', '.join(self.aliases)}" if self.aliases else ""),
            f"  type      {self.type}",
            f"  title     {self.title}",
        ]
        for name, value in self.fields.items():
            if name in ("title", "author"):
                continue
            lines.append(f"  {name:<9} {value}")
        for att in self.attachments:
            lines.append(f"  attach    {att.path} ({att.source})")
        for name, prov in sorted(self.provenance.items()):
            lines.append(f"  origin    {name:<12} <- {prov['source']}")
        return "\n".join(lines)
