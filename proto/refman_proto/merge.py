"""PROTOTYPE — merge two references (Q3, Q13)."""

from __future__ import annotations

from .model import Reference

# Lower wins: manual work beats automation.
PRECEDENCE = {"manual": 0, "doi": 1, "arxiv": 1, "bibtex": 2, "pdf": 3, "unknown": 9}


def _rank(ref: Reference, field_name: str) -> int:
    source = (ref.provenance.get(field_name) or {}).get("source", "unknown")
    return PRECEDENCE.get(source, 9)


def merge(keep: Reference, other: Reference) -> tuple[Reference, dict]:
    """Fold `other` into `keep`; `keep` retains identity and key.

    Returns a report instead of deciding silently: what won, what lost, which attachments
    were added.
    """
    report = {"kept_id": keep.id, "dropped_id": other.id, "fields": [], "attachments": 0, "aliases": []}

    for name, value in other.fields.items():
        if name not in keep.fields:
            keep.fields[name] = value
            keep.provenance[name] = other.provenance.get(name, {"source": "unknown"})
            report["fields"].append((name, "added", other.provenance.get(name, {}).get("source", "?")))
            continue

        if keep.fields[name] == value:
            continue

        winner, loser = (keep, other) if _rank(keep, name) <= _rank(other, name) else (other, keep)
        report["fields"].append(
            (
                name,
                f"{winner.fields[name]!r} wins over {loser.fields[name]!r}",
                winner.provenance.get(name, {}).get("source", "?"),
            )
        )
        keep.fields[name] = winner.fields[name]
        keep.provenance[name] = winner.provenance.get(name, {"source": "unknown"})

    known = {a.sha256 for a in keep.attachments}
    for att in other.attachments:
        if att.sha256 not in known:
            keep.attachments.append(att)
            known.add(att.sha256)
            report["attachments"] += 1

    for alias in [other.citation_key, *other.aliases]:
        if alias and alias != keep.citation_key and alias not in keep.aliases:
            keep.aliases.append(alias)
            report["aliases"].append(alias)

    return keep, report
