"""PROTOTYPE — the API: nine methods, domain objects instead of field details (Q6, Q17)."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from .keys import KeyFn, default_key, ensure_unique
from .merge import merge as merge_refs
from .model import Attachment, Reference, now
from .plugins import Registry
from .store import DefaultLayout, DirectoryRepository


class ReferenceManager:
    def __init__(
        self,
        root: str | Path,
        *,
        layout: DefaultLayout | None = None,
        key_fn: KeyFn = default_key,
        unique_keys: bool = True,
        registry: Registry | None = None,
    ) -> None:
        self.layout = layout or DefaultLayout(root)
        self.repo = DirectoryRepository(self.layout)
        self.key_fn = key_fn
        self.unique_keys = unique_keys
        self.registry = registry or Registry()
        self.notes: list[str] = []
        self.repo.load()

    # --- 1. add -------------------------------------------------------------
    def add(
        self,
        fields: dict[str, Any],
        *,
        type: str = "article",
        key: str | None = None,
        source: str = "manual",
    ) -> Reference:
        """Create a reference — or fold it into an existing one."""
        existing = self._match(fields)
        if existing is not None:
            incoming = Reference.create(type, key or existing.citation_key, fields, source)
            _, report = merge_refs(existing, incoming)
            self.notes.append(f"add: recognised as duplicate, folded into {existing.citation_key}")
            self.repo.save(existing)
            existing.last_report = report  # type: ignore[attr-defined]
            return existing

        reference = Reference.create(type, key or "", fields, source)
        wanted = key or self.key_fn(reference, frozenset(self.repo.keys()))
        if self.unique_keys:
            final, collided = ensure_unique(wanted, self.repo.keys())
            if collided:
                self.notes.append(f"key '{wanted}' was taken -> '{final}'")
            wanted = final
        reference.citation_key = wanted
        self.repo.save(reference)
        return reference

    def _match(self, fields: dict[str, Any]) -> Reference | None:
        doi = (fields.get("DOI") or "").lower()
        if doi:
            for ref in self.repo.all():
                if (ref.fields.get("DOI") or "").lower() == doi:
                    return ref
        title = (fields.get("title") or "").strip().lower()
        if title:
            for ref in self.repo.all():
                if (ref.fields.get("title") or "").strip().lower() == title:
                    return ref
        return None

    # --- 2. import_from -----------------------------------------------------
    def import_from(self, path: str | Path) -> list[Reference]:
        path = str(path)
        importer = self.registry.importer_for(path)
        if importer is None:
            raise ValueError(f"no importer for {path}")
        raw, warnings = importer.load(path)
        self.notes.extend(warnings)
        out = []
        for item in raw:
            out.append(self.add(item["fields"], type=item["type"], key=item["key"], source=item["_source"]))
        return out

    # --- 3. export_to -------------------------------------------------------
    def export_to(self, path: str | Path, fmt: str = "bibtex") -> Path:
        if fmt != "bibtex":
            raise ValueError(f"format {fmt} not implemented in the prototype")
        lines = []
        for ref in self.repo.all():
            etype = "article" if ref.type in ("article-journal", "article") else ref.type
            lines.append(f"@{etype}{{{ref.citation_key},")
            lines.append(f"  title = {{{ref.title}}},")
            if ref.authors():
                lines.append(f"  author = {{{' and '.join(ref.authors())}}},")
            if ref.year != "n.d.":
                lines.append(f"  year = {{{ref.year}}},")
            if ref.fields.get("DOI"):
                lines.append(f"  doi = {{{ref.fields['DOI']}}},")
            lines.append("}")
            lines.append("")
        target = Path(path)
        target.write_text("\n".join(lines), encoding="utf-8")
        return target

    # --- 4. find ------------------------------------------------------------
    def find(self, query: str) -> list[Reference]:
        q = query.lower()
        return [
            r
            for r in self.repo.all()
            if q in r.title.lower() or q in r.citation_key.lower() or any(q in a.lower() for a in r.authors())
        ]

    # --- 5. merge -----------------------------------------------------------
    def merge(self, keep_key: str, other_key: str) -> dict:
        keep = self.repo.find_by_key(keep_key)
        other = self.repo.find_by_key(other_key)
        if keep is None or other is None:
            raise KeyError("key not found")
        merged, report = merge_refs(keep, other)
        self.repo.delete(other.id)
        self.repo.save(merged)
        return report

    # --- 6. cite ------------------------------------------------------------
    def cite(self, key: str, style: str = "author-year") -> str:
        ref = self.repo.find_by_key(key)
        if ref is None:
            raise KeyError(key)
        family = ref.authors()[0] if ref.authors() else ref.title
        if style == "author-year":
            return f"{family} ({ref.year})"
        if style == "numeric":
            return f"[{sorted(self.repo.keys()).index(ref.citation_key) + 1}]"
        raise ValueError(style)

    # --- 7. attach ----------------------------------------------------------
    def attach(self, key: str, path: str | Path, source: str = "manual") -> Attachment:
        ref = self.repo.find_by_key(key)
        if ref is None:
            raise KeyError(key)
        data = Path(path).read_bytes()
        att = Attachment(
            path=str(path), sha256=hashlib.sha256(data).hexdigest()[:16], added=now(), source=source
        )
        if att.sha256 not in {a.sha256 for a in ref.attachments}:
            ref.attachments.append(att)
            self.repo.save(ref)
        return att

    # --- 8. organize --------------------------------------------------------
    def organize(self) -> list[tuple[str, str]]:
        moves = []
        for ref in self.repo.all():
            move = self.repo.organize(ref)
            if move:
                moves.append((str(move[0]), str(move[1])))
        return moves

    # --- 9. reconcile -------------------------------------------------------
    def reconcile(self) -> dict:
        report = self.repo.reconcile()
        for ref_id, path in report["missing"]:
            self.notes.append(f"missing: {path} (index knows {ref_id})")
        for path in report["orphaned"]:
            self.notes.append(f"orphaned: {path} (no metadata)")
        for ref_id, path in report["adopted"]:
            self.notes.append(f"adopted: {path}")
        return report
