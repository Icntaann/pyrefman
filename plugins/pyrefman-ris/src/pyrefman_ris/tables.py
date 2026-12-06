"""The RIS record types and tags this plugin knows, and what each becomes in CSL.

Kept out of the parser so the other direction of the format can mirror the same tables
instead of restating them, and so a catalogue tag that is added here is added in one place.
"""

from __future__ import annotations

#: RIS record type -> CSL item type. ``GEN`` is RIS's generic record; CSL's nearest
#: counterpart is ``article``, the same type an unknown record gets.
TYPE_TO_CSL: dict[str, str] = {
    "JOUR": "article-journal",
    "BOOK": "book",
    "CHAP": "chapter",
    "CONF": "paper-conference",
    "CPAPER": "paper-conference",
    "THES": "thesis",
    "RPRT": "report",
    "GEN": "article",
}

#: What an unknown record type becomes. It is imported, not dropped.
FALLBACK_TYPE = "article"

#: CSL field -> the RIS tags that carry it, best first. A field takes the first tag of
#: its list that the block actually has, so a catalogue's ``T2`` and a hand-written
#: ``JF`` do not fight over the container title.
FIELD_TAGS: dict[str, tuple[str, ...]] = {
    "author": ("AU", "A1"),
    "editor": ("A2", "ED"),
    "title": ("TI", "T1"),
    "container-title": ("JO", "JF", "JA", "T2"),
    "collection-title": ("T3",),
    "publisher": ("PB",),
    "publisher-place": ("CY", "AD"),
    "issued": ("Y1", "PY", "DA"),
    "volume": ("VL",),
    "issue": ("IS",),
    "page": ("SP", "EP"),
    "DOI": ("DO",),
    "URL": ("UR",),
    "abstract": ("AB",),
    "keyword": ("KW",),
    "note": ("N1",),
}

#: Every non-framing tag this plugin maps. Anything else is named in the report.
KNOWN_TAGS = frozenset(tag for tags in FIELD_TAGS.values() for tag in tags)
