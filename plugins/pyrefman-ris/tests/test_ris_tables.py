"""The RIS tables, exercised row by row.

A tag only means something once the framed block around it is read, so these cases go
through the façade: one minimal record per row, imported or exported, never the table in
isolation. The literals are RIS's own vocabulary; the structural cases keep the two
directions of the table in step.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pyrefman_ris import entries_from_text
from pyrefman_ris.tables import (
    CSL_TO_TYPE,
    FALLBACK_RIS_TYPE,
    FALLBACK_TYPE,
    FIELD_TAGS,
    KNOWN_TAGS,
    PAGE_TAGS,
    TYPE_TO_CSL,
)
from ris_support import manager_at

KNOWN_TYPES = {
    "JOUR": "article-journal",
    "BOOK": "book",
    "CHAP": "chapter",
    "CONF": "paper-conference",
    "THES": "thesis",
    "RPRT": "report",
}

#: The value each field gets, and what CSL makes of it. Everything else passes through.
SAMPLES: dict[str, tuple[str, object]] = {
    "author": ("Smith, Jane", [{"family": "Smith", "given": "Jane"}]),
    "editor": ("Doe, John", [{"family": "Doe", "given": "John"}]),
    "issued": ("2020/05/01/", {"date-parts": [[2020, 5, 1]]}),
}


def block(lines: str, ris_type: str = "JOUR") -> str:
    return f"TY  - {ris_type}\n{lines}ER  - \n"


def record(tag: str, value: str, ris_type: str = "JOUR") -> str:
    return block(f"{tag}  - {value}\n", ris_type)


@pytest.mark.parametrize("ris_type,csl", sorted(KNOWN_TYPES.items()))
def test_a_known_record_type_lands_on_its_csl_type(ris_type: str, csl: str) -> None:
    (entry,), warnings = entries_from_text(record("TI", "A Work", ris_type))
    assert (entry.type, warnings) == (csl, [])


@pytest.mark.parametrize("ris_type", sorted(TYPE_TO_CSL))
def test_every_record_type_in_the_table_is_answered(ris_type: str) -> None:
    (entry,), warnings = entries_from_text(record("TI", "A Work", ris_type))
    assert entry.type == TYPE_TO_CSL[ris_type]
    assert warnings == []


@pytest.mark.parametrize("ris_type", ["DATASET", "zzz"])
def test_an_unknown_record_type_is_imported_and_named(ris_type: str) -> None:
    (entry,), warnings = entries_from_text(record("TI", "A Work", ris_type))
    assert entry.type == FALLBACK_TYPE
    assert any(ris_type in warning for warning in warnings)


@pytest.mark.parametrize(
    "field,tag",
    [(field, tag) for field, tags in sorted(FIELD_TAGS.items()) for tag in tags],
    ids=lambda value: value if isinstance(value, str) else "",
)
def test_every_tag_carries_its_field(field: str, tag: str) -> None:
    value, expected = SAMPLES.get(field, ("value", "value"))
    (entry,), warnings = entries_from_text(record(tag, value))
    assert entry.fields[field] == expected
    assert warnings == []


@pytest.mark.parametrize(
    "field",
    sorted(
        field
        for field, tags in FIELD_TAGS.items()
        if len(tags) > 1 and field not in ("author", "editor")
    ),
)
def test_the_first_tag_present_wins(field: str) -> None:
    value, expected = SAMPLES.get(field, ("value", "value"))
    first, second = FIELD_TAGS[field][0], FIELD_TAGS[field][1]
    (entry,), _ = entries_from_text(block(f"{first}  - {value}\n{second}  - other\n"))
    assert entry.fields[field] == expected


def test_the_page_tags_become_one_page_string() -> None:
    start, end = PAGE_TAGS
    (entry,), _ = entries_from_text(block(f"{start}  - 2309\n{end}  - 2327\n"))
    assert entry.fields["page"] == "2309-2327"


@pytest.mark.parametrize("field", ["author", "editor"])
def test_a_name_field_collects_every_tag_that_carries_it(field: str) -> None:
    first, second = FIELD_TAGS[field][:2]
    (entry,), _ = entries_from_text(block(f"{first}  - Smith, Jane\n{second}  - Doe, John\n"))
    assert entry.fields[field] == [
        {"family": "Smith", "given": "Jane"},
        {"family": "Doe", "given": "John"},
    ]


@pytest.mark.parametrize("tag", sorted(KNOWN_TAGS))
def test_no_mapped_tag_is_reported_as_unknown(tag: str) -> None:
    _, warnings = entries_from_text(record(tag, "value"))
    assert not any("unknown RIS tag" in warning for warning in warnings)


@pytest.mark.parametrize("csl,ris_type", sorted(CSL_TO_TYPE.items()))
def test_every_csl_type_is_written_as_a_record_type_that_means_it(
    csl: str, ris_type: str, tmp_path: Path
) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "A Work"}, type=csl, key="work")
    written = manager.export_to(tmp_path / "out.ris", fmt="ris")

    assert f"TY  - {ris_type}" in written.read_text(encoding="utf-8")
    (entry,), _ = entries_from_text(written.read_text(encoding="utf-8"))
    assert entry.type == TYPE_TO_CSL[ris_type]


def test_a_csl_type_without_a_counterpart_falls_back_on_export(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add({"title": "A Dataset"}, type="dataset", key="dataset")
    written = manager.export_to(tmp_path / "out.ris", fmt="ris")
    assert f"TY  - {FALLBACK_RIS_TYPE}" in written.read_text(encoding="utf-8")
