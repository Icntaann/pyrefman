"""PROTOTYPE — map BibTeX types onto CSL types (ADR 0002, Q19)."""

from __future__ import annotations

BIBTEX_TO_CSL = {
    "article": "article-journal",
    "book": "book",
    "booklet": "pamphlet",
    "inbook": "chapter",
    "incollection": "chapter",
    "inproceedings": "paper-conference",
    "conference": "paper-conference",
    "manual": "report",
    "mastersthesis": "thesis",
    "phdthesis": "thesis",
    "misc": "article",
    "online": "webpage",
    "patent": "patent",
    "periodical": "periodical",
    "proceedings": "book",
    "software": "software",
    "techreport": "report",
    "unpublished": "manuscript",
}


def csl_type(bibtex_type: str) -> tuple[str, str | None]:
    """Return (CSL type, warning or None) — unknown types fall back to 'article'."""
    key = bibtex_type.lower()
    if key in BIBTEX_TO_CSL:
        return BIBTEX_TO_CSL[key], None
    return "article", f"unknown BibTeX type '@{bibtex_type}' -> 'article'"
