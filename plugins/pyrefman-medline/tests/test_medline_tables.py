"""The MEDLINE tables, exercised row by row.

Both PubMed variants are read through the same entry point, and each table says what one
tag, month name or publication type means. A row gets a minimal ``.nbib`` record carrying
just that value.
"""

from __future__ import annotations

import pytest
from pyrefman_medline import _FIELDS, _KNOWN_TAGS, _MONTHS, _PUBLICATION_TYPES, entries_from_text


def record(*lines: str) -> str:
    return "".join(f"{line}\n" for line in lines) + "\n"


@pytest.mark.parametrize("tag,csl", sorted(_FIELDS.items()))
def test_every_field_tag_lands_on_its_csl_field(tag: str, csl: str) -> None:
    lines = ["PMID- 1"]
    if tag != "TI":
        lines.append("TI  - A Work")
    lines.append(f"{tag}  - value")
    entries, warnings = entries_from_text(record(*lines))
    assert entries[0].fields[csl] == "value"
    assert warnings == []


@pytest.mark.parametrize("publication_type,csl", sorted(_PUBLICATION_TYPES.items()))
def test_every_publication_type_lands_on_its_csl_type(publication_type: str, csl: str) -> None:
    entries, _ = entries_from_text(record(f"PT  - {publication_type}", "TI  - A Work", "PMID- 1"))
    assert entries[0].type == csl


@pytest.mark.parametrize("name,number", sorted(_MONTHS.items()))
def test_every_month_name_becomes_its_number(name: str, number: int) -> None:
    entries, _ = entries_from_text(record(f"DP  - 2016 {name} 19", "TI  - A Work", "PMID- 1"))
    assert entries[0].fields["issued"] == {"date-parts": [[2016, number, 19]]}


@pytest.mark.parametrize("tag", sorted(_KNOWN_TAGS))
def test_every_known_tag_is_read_without_a_report_line(tag: str) -> None:
    _, warnings = entries_from_text(record(f"{tag}  - value", "TI  - A Work", "PMID- 1"))
    assert not any(f"unknown tag {tag}" in warning for warning in warnings)
