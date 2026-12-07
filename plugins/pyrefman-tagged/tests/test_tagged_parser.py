"""The shared parser and the ISI tag table it is driven by."""

from __future__ import annotations

import re

import pytest
from pyrefman_tagged import entries_from_text
from pyrefman_tagged.dialect import ISI, Dialect
from pyrefman_tagged.parser import read_tagged


@pytest.mark.parametrize(("tag", "csl_field"), sorted(ISI.fields.items()))
def test_every_isi_field_row_imports_its_csl_field(tag: str, csl_field: str) -> None:
    if tag == ISI.title_tag:
        body = f"PT J\n{tag} the value\nER\n"
    else:
        body = f"PT J\nTI A record\n{tag} the value\nER\n"

    entries, warnings = entries_from_text(body)

    assert warnings == []
    assert entries[0].fields[csl_field] == "the value"


def test_records_split_at_the_next_record_header_even_without_an_end_tag() -> None:
    body = "PT J\nTI The first record\nPT J\nTI The second record\n"

    entries, warnings = entries_from_text(body)

    assert warnings == []
    assert [entry.fields["title"] for entry in entries] == [
        "The first record",
        "The second record",
    ]


DEMO = Dialect(
    name="demo",
    tag_line=re.compile(r"^([A-Z][A-Z0-9])(?:[ \t](.*))?$"),
    fields={"T1": "title", "JO": "container-title"},
    title_tag="T1",
    record_start="RT",
    record_end=None,
    blank_line_ends=True,
    type_tags=("RT",),
    type_names={"journal article": "article-journal"},
    default_type="article",
    author_tags=("A1",),
    keyword_tags=("K1",),
    date_tags=("YR",),
    start_page_tags=("SP",),
    end_page_tags=("OP",),
    doi_tags=("DO",),
    identifiers={"UI": "refworks"},
    structural_tags=frozenset({"RT", "A1", "T1", "JO", "K1", "YR", "SP", "OP", "DO", "UI"}),
)


def test_a_second_dialect_is_a_table_not_another_parser() -> None:
    body = (
        "RT Journal Article\n"
        "A1 Smith, Jane\n"
        "T1 A demo record\n"
        "JO Demo Journal\n"
        "YR 2020\n"
        "SP 10\n"
        "OP 20\n"
        "DO 10.1000/demo\n"
        "UI 42\n"
        "\n"
        "RT Journal Article\n"
        "T1 Another record\n"
    )

    entries, warnings = read_tagged(body, DEMO)

    assert warnings == []
    assert [entry.fields["title"] for entry in entries] == ["A demo record", "Another record"]
    first = entries[0]
    assert first.type == "article-journal"
    assert first.fields["author"] == [{"family": "Smith", "given": "Jane"}]
    assert first.fields["container-title"] == "Demo Journal"
    assert first.fields["issued"] == {"date-parts": [[2020]]}
    assert first.fields["page"] == "10-20"
    assert first.fields["DOI"] == "10.1000/demo"
    assert first.custom["identifiers"] == {"refworks": "42"}
