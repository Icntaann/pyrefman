"""PROTOTYPE — importers as plugins (Q5, Q8)."""

from __future__ import annotations

import json
import re
from typing import Any

from .types import csl_type

ENTRY = re.compile(r"@(\w+)\s*\{\s*([^,]+),(.*?)\n\}", re.S)
FIELD = re.compile(r"(\w+)\s*=\s*\{(.*?)\}\s*,?\s*(?=\w+\s*=|$)", re.S)


def _people(raw: str) -> list[dict[str, str]]:
    out = []
    for chunk in re.split(r"\s+and\s+", raw.strip()):
        if not chunk:
            continue
        if "," in chunk:
            family, given = chunk.split(",", 1)
            out.append({"family": family.strip(), "given": given.strip()})
        else:
            out.append({"literal": chunk.strip()})
    return out


def _to_csl(fields: dict[str, str]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    mapping = {
        "title": "title",
        "journal": "container-title",
        "booktitle": "container-title",
        "publisher": "publisher",
        "doi": "DOI",
        "volume": "volume",
        "number": "issue",
        "pages": "page",
        "url": "URL",
        "abstract": "abstract",
        "keywords": "keyword",
    }
    for src, dst in mapping.items():
        if src in fields:
            out[dst] = fields[src]
    if "author" in fields:
        out["author"] = _people(fields["author"])
    if "editor" in fields:
        out["editor"] = _people(fields["editor"])
    year = fields.get("year")
    if year:
        out["issued"] = {"date-parts": [[int(year)]]}
    return out


class BibTeXImporter:
    name = "bibtex"
    extensions = (".bib",)

    def load(self, path: str) -> tuple[list[dict[str, Any]], list[str]]:
        text = open(path, encoding="utf-8").read()
        entries, warnings = [], []
        for m in ENTRY.finditer(text):
            bib_type, key, body = m.group(1), m.group(2).strip(), m.group(3)
            fields = {k.lower(): v.strip() for k, v in FIELD.findall(body)}
            csl, warning = csl_type(bib_type)
            if warning:
                warnings.append(f"{key}: {warning}")
            entries.append({"key": key, "type": csl, "fields": _to_csl(fields), "_source": "bibtex"})
        return entries, warnings


class CslJsonImporter:
    name = "csl-json"
    extensions = (".json",)

    def load(self, path: str) -> tuple[list[dict[str, Any]], list[str]]:
        data = json.loads(open(path, encoding="utf-8").read())
        items = data if isinstance(data, list) else [data]
        out = []
        for item in items:
            out.append(
                {
                    "key": item.get("citation-key") or item.get("id", ""),
                    "type": item.get("type", "article"),
                    "fields": {k: v for k, v in item.items() if k not in ("id", "type", "citation-key")},
                    "_source": "csl-json",
                }
            )
        return out, []


class DemoDoiResolver:
    """Stands in for a real resolver (Crossref). No network in the prototype."""

    name = "doi-demo"
    _store = {
        "10.1234/widgets": {
            "DOI": "10.1234/widgets",
            "title": "On Widgets",
            "author": [{"family": "Smith", "given": "Jane"}],
            "issued": {"date-parts": [[2020]]},
            "container-title": "Journal of Widgets",
            "page": "1-10",
        }
    }

    def resolve(self, identifier: str) -> tuple[dict[str, Any] | None, str | None]:
        if identifier in self._store:
            return dict(self._store[identifier]), None
        return None, f"DOI {identifier} not resolvable (demo resolver knows only one)"
