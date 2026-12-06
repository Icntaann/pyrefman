"""Folding one reference into another, with a report of what won and why."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any

from .model import Reference, now

#: Lower wins. Manual work beats automation, a registered identifier beats a scrape.
#: A resolver is ranked by the scheme it answered for, not by its own name: a plugin
#: called crossref answers for doi and must rank like one.
#: Two PDF sources, because a deliberate XMP embedding and an old DocInfo dictionary are
#: not equally trustworthy. DocInfo ranks last: it is written by whatever produced the file.
PRECEDENCE = {
    "manual": 0,
    "doi": 1,
    "arxiv": 1,
    "isbn": 1,
    "bibtex": 2,
    "pdf": 3,
    "pdf-xmp": 3,
    "pdf-docinfo": 4,
}
UNKNOWN_SOURCE = 9


@dataclass(frozen=True)
class FieldDecision:
    """What happened to one field during a merge.

    Both values are kept: a conflict the reader cannot reconstruct is no better than
    a silently dropped one.
    """

    name: str
    outcome: str
    source: str
    value: Any
    rejected: Any = None


@dataclass
class MergeReport:
    """The account of a merge: which reference survived, and what was decided."""

    kept_id: str
    folded_id: str
    fields: list[FieldDecision] = field(default_factory=list)
    attachments_added: int = 0
    aliases_added: list[str] = field(default_factory=list)
    #: Aliases the folded reference brought that another reference already owns.
    aliases_dropped: list[str] = field(default_factory=list)

    @property
    def conflicts(self) -> list[FieldDecision]:
        """Decisions where the two sources disagreed, whichever value won."""
        return [decision for decision in self.fields if decision.outcome in {"replaced", "kept"}]


def _source(reference: Reference, name: str) -> str:
    return (reference.provenance.get(name) or {}).get("source", "unknown")


def _rank(reference: Reference, name: str) -> int:
    provenance = reference.provenance.get(name) or {}
    rank_key = provenance.get("scheme") or provenance.get("source") or "unknown"
    return PRECEDENCE.get(rank_key, UNKNOWN_SOURCE)


def _union_attachments(keep: Reference, other: Reference, report: MergeReport) -> None:
    known = {attachment.sha256 for attachment in keep.attachments}
    for attachment in other.attachments:
        if attachment.sha256 in known:
            continue
        keep.attachments.append(attachment)
        known.add(attachment.sha256)
        report.attachments_added += 1


def merge(keep: Reference, other: Reference) -> tuple[Reference, MergeReport]:
    """Fold ``other`` into ``keep``; the result keeps ``keep``'s identity and key.

    Returns a new Reference rather than mutating ``keep``: the caller writes the record
    before the index replaces its object, so a failed write leaves the index stale
    instead of the data. Precedence is decided per field, not per reference — a PDF may
    lose the title and win the page range.
    """
    merged = replace(
        keep,
        fields=dict(keep.fields),
        aliases=list(keep.aliases),
        attachments=list(keep.attachments),
        provenance=dict(keep.provenance),
        foreign_custom={**other.foreign_custom, **keep.foreign_custom},
        # Identifiers the other record carried — an arXiv id, say — must survive the fold,
        # or the next lookup stops recognising the work.
        refman_extra={**other.refman_extra, **keep.refman_extra},
    )
    report = MergeReport(kept_id=keep.id, folded_id=other.id)

    for name, value in other.fields.items():
        if name not in merged.fields:
            merged.fields[name] = value
            merged.provenance[name] = other.provenance.get(name, {"source": "unknown", "at": now()})
            report.fields.append(FieldDecision(name, "added", _source(other, name), value))
            continue

        if merged.fields[name] == value:
            continue

        if _rank(other, name) < _rank(merged, name):
            report.fields.append(
                FieldDecision(name, "replaced", _source(other, name), value, merged.fields[name])
            )
            merged.fields[name] = value
            merged.provenance[name] = other.provenance.get(name, {"source": "unknown", "at": now()})
        else:
            report.fields.append(
                FieldDecision(name, "kept", _source(merged, name), merged.fields[name], value)
            )

    _union_attachments(merged, other, report)

    for alias in other.all_keys():
        if alias and alias != merged.citation_key and alias not in merged.aliases:
            merged.aliases.append(alias)
            report.aliases_added.append(alias)

    return merged, report
