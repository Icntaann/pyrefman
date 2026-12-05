"""Folding one reference into another, with a report of what won and why."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .model import Reference

#: Lower wins. Manual work beats automation, a registered identifier beats a scrape.
PRECEDENCE = {"manual": 0, "doi": 1, "arxiv": 1, "isbn": 1, "bibtex": 2, "pdf": 3}
UNKNOWN_SOURCE = 9


@dataclass(frozen=True)
class FieldDecision:
    """What happened to one field during a merge."""

    name: str
    outcome: str
    source: str
    value: Any


@dataclass
class MergeReport:
    """The account of a merge: which reference survived, and what was decided."""

    kept_id: str
    folded_id: str
    fields: list[FieldDecision] = field(default_factory=list)
    attachments_added: int = 0
    aliases_added: list[str] = field(default_factory=list)

    @property
    def conflicts(self) -> list[FieldDecision]:
        """Decisions where two sources disagreed."""
        return [decision for decision in self.fields if decision.outcome == "replaced"]


def _source(reference: Reference, name: str) -> str:
    return (reference.provenance.get(name) or {}).get("source", "unknown")


def _rank(reference: Reference, name: str) -> int:
    return PRECEDENCE.get(_source(reference, name), UNKNOWN_SOURCE)


def merge(keep: Reference, other: Reference) -> MergeReport:
    """Fold ``other`` into ``keep``; ``keep`` retains its identity and citation key.

    Precedence is decided per field, not per reference: a PDF may lose the title and
    win the page range. Every decision lands in the report instead of being applied
    silently.
    """
    report = MergeReport(kept_id=keep.id, folded_id=other.id)

    for name, value in other.fields.items():
        if name not in keep.fields:
            keep.fields[name] = value
            keep.provenance[name] = other.provenance.get(name, {"source": "unknown"})
            report.fields.append(FieldDecision(name, "added", _source(other, name), value))
            continue

        if keep.fields[name] == value:
            continue

        if _rank(other, name) < _rank(keep, name):
            keep.fields[name] = value
            keep.provenance[name] = other.provenance.get(name, {"source": "unknown"})
            report.fields.append(FieldDecision(name, "replaced", _source(other, name), value))
        else:
            report.fields.append(
                FieldDecision(name, "kept", _source(keep, name), keep.fields[name])
            )

    known = {attachment.get("sha256") for attachment in keep.attachments}
    for attachment in other.attachments:
        if attachment.get("sha256") not in known:
            keep.attachments.append(attachment)
            known.add(attachment.get("sha256"))
            report.attachments_added += 1

    for alias in other.all_keys():
        if alias and alias != keep.citation_key and alias not in keep.aliases:
            keep.aliases.append(alias)
            report.aliases_added.append(alias)

    return report
