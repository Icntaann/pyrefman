"""The tagged-text tables, exercised row by row.

The package serves four dialects, each with a type table and a field table. A row is
checked in the dialect that owns it: one minimal record carrying that value, read through
the dialect's own text entry point. Ovid's field table already has a row-by-row file of its
own, so only its type table is repeated here.
"""

from __future__ import annotations

import pyrefman_tagged
import pytest
from pyrefman_tagged import ovid, refer, refworks
from pyrefman_tagged.dialect import _ISI_TYPES, _REFER_TYPES, ISI, REFER
from pyrefman_tagged.ovid import _TYPE_NAMES as _OVID_TYPES
from pyrefman_tagged.refworks import _REFWORKS_TYPES, REFWORKS


def isi(name: str, tag: str = "PT") -> str:
    return f"FN ISI Export Format\nVR 1.0\n\n{tag} {name}\nTI A Work\nER\n\nEF\n"


def refer_text(name: str, tag: str = "T") -> str:
    return f"%0 {name}\n%{tag} A Work\n"


def refworks_text(name: str, tag: str = "T1") -> str:
    return f"RT {name}\n{tag} A Work\n"


def ovid_text(name: str) -> str:
    return f"<1>\nPublication Type\n  {name}\nTitle\n  A Work\n\n"


TYPE_CASES = [
    ("isi", isi, _ISI_TYPES),
    ("refer", refer_text, _REFER_TYPES),
    ("refworks", refworks_text, _REFWORKS_TYPES),
]

READERS = {
    "isi": pyrefman_tagged.entries_from_text,
    "refer": refer.entries_from_text,
    "refworks": refworks.entries_from_text,
}


@pytest.mark.parametrize(
    "dialect,name,csl",
    [
        (dialect, name, csl)
        for dialect, _, table in TYPE_CASES
        for name, csl in sorted(table.items())
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
def test_every_type_name_reads_as_its_csl_type(dialect: str, name: str, csl: str) -> None:
    build = next(build for name_, build, _ in TYPE_CASES if name_ == dialect)
    entries, _ = READERS[dialect](build(name))
    assert entries[0].type == csl


@pytest.mark.parametrize("name,csl", sorted(_OVID_TYPES.items()))
def test_every_ovid_publication_type_reads_as_its_csl_type(name: str, csl: str) -> None:
    entries, _ = ovid.entries_from_text(ovid_text(name))
    assert entries[0].type == csl


def with_field(dialect: str, tag: str) -> str:
    """One record of ``dialect`` carrying ``value`` under ``tag`` beside a title."""
    if dialect == "isi":
        return f"FN ISI Export Format\nVR 1.0\n\nPT J\nTI A Work\n{tag} value\nER\n\nEF\n"
    if dialect == "refer":
        return f"%0 Book\n%T A Work\n%{tag} value\n"
    return f"RT Journal Article\nT1 A Work\n{tag} value\n"


FIELD_CASES = [
    (dialect.name, tag, csl)
    for dialect in (ISI, REFER, REFWORKS)
    for tag, csl in sorted(dialect.fields.items())
    if tag != dialect.title_tag
]


@pytest.mark.parametrize("dialect,tag,csl", FIELD_CASES)
def test_every_field_tag_lands_on_its_csl_field(dialect: str, tag: str, csl: str) -> None:
    entries, _ = READERS[dialect](with_field(dialect, tag))
    assert entries[0].fields[csl] == "value"
