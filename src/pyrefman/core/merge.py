"""Folding one reference into another, with a report of what won and why."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any

from .model import Reference, now

#: Lower wins. Manual work beats automation, a registered identifier beats a scrape.
#: A resolver is ranked by the scheme it answered for, not by its own name: a plugin
#: called crossref answers for doi and must rank like one.
#: Three PDF sources, because a deliberate XMP embedding, an old DocInfo dictionary and a
#: value read out of the visible text are not equally trustworthy. DocInfo ranks last: it
#: is written by whatever produced the file; a text hit is the last resort (ADR-0009).
PRECEDENCE = {
    "manual": 0,
    "doi": 1,
    "arxiv": 1,
    "isbn": 1,
    "bibtex": 2,
    "pdf": 3,
    "pdf-xmp": 3,
    "pdf-docinfo": 4,
    "pdf-text": 4,
}
UNKNOWN_SOURCE = 9


@dataclass(frozen=True)
class FieldDecision:
    """What happened to one field during a merge.

    Both values are kept: a conflict the reader cannot reconstruct is no better than a
    silently dropped one.

    Attributes
    ----------
    name : str
        The CSL field.
    outcome : str
        ``"added"`` when only the folded reference had it, ``"replaced"`` when the
        folded value won, ``"kept"`` when the surviving record's value won.
    source : str
        Where the value that ended up in the record came from.
    value : Any
        That value.
    rejected : Any
        The value that lost, when there was a conflict.
    """

    name: str
    outcome: str
    source: str
    value: Any
    rejected: Any = None


@dataclass
class MergeReport:
    """The account of a merge: which reference survived, and what was decided.

    Attributes
    ----------
    kept_id : str
        Identity of the reference that survived.
    folded_id : str
        Identity of the reference that was folded into it. That identity is gone.
    fields : list of FieldDecision
        One entry per field the fold touched: added, replaced or kept.
    attachments_added : int
        How many files the folded reference brought that were not already there.
    aliases_added : list of str
        Keys of the folded reference that are now aliases of the survivor.
    aliases_dropped : list of str
        Aliases the folded reference brought that another reference already owns.
    """

    kept_id: str
    folded_id: str
    fields: list[FieldDecision] = field(default_factory=list)
    attachments_added: int = 0
    aliases_added: list[str] = field(default_factory=list)
    #: Aliases the folded reference brought that another reference already owns.
    aliases_dropped: list[str] = field(default_factory=list)

    @property
    def conflicts(self) -> list[FieldDecision]:
        """The decisions where the two sources disagreed, whichever value won.

        Returns
        -------
        list of FieldDecision
            Every ``replaced`` and ``kept`` entry, but not plain additions.
        """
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


def _union_collections(keep: Reference, other: Reference) -> None:
    """File the survivor into every collection either record was filed in.

    Order is the survivor's, then whatever the folded record adds, so a merge reads as
    the older filing with the newcomer's places appended.
    """
    for path in other.collections:
        if path not in keep.collections:
            keep.collections.append(path)


def merge(keep: Reference, other: Reference) -> tuple[Reference, MergeReport]:
    """Fold ``other`` into ``keep``; the result keeps ``keep``'s identity and key.

    Returns a new Reference rather than mutating ``keep``: the caller writes the record
    before the index replaces its object, so a failed write leaves the index stale
    instead of the data. Precedence is decided per field, not per reference — a PDF may
    lose the title and win the page range.

    Parameters
    ----------
    keep : Reference
        The record that survives. Its identity, key and aliases are the starting point.
    other : Reference
        The record that is folded in. It is not modified.

    Returns
    -------
    merged : Reference
        A new record carrying both sets of fields, the union of both sets of files, the
        union of both sets of collections, the surviving key plus the folded one as an
        alias, and the provenance of whichever value won each field.
    report : MergeReport
        What was decided, so a caller can show the user what a fold changed.

    Notes
    -----
    Precedence comes from :data:`PRECEDENCE`, read through the provenance scheme: a
    resolver ranks by the scheme it answered for, so a plugin called ``crossref`` ranks
    like a DOI, not like a stranger.
    """
    merged = replace(
        keep,
        fields=dict(keep.fields),
        aliases=list(keep.aliases),
        attachments=list(keep.attachments),
        collections=list(keep.collections),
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
    _union_collections(merged, other)

    for alias in other.all_keys():
        if alias and alias != merged.citation_key and alias not in merged.aliases:
            merged.aliases.append(alias)
            report.aliases_added.append(alias)

    return merged, report
