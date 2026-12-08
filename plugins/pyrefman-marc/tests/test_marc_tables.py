"""The MARC tables, exercised row by row.

MARC has no type table — the leader and the host item decide — but it does have a set of
tags this importer takes and a language code table. Each row is one small MARCXML record;
the case reads the field or the report line that row is responsible for.
"""

from __future__ import annotations

import pytest
from pyrefman_marc import _LANGUAGES, _MAPPED_TAGS, entries_from_text

HEADER = """\
<?xml version="1.0" encoding="UTF-8"?>
<collection xmlns="http://www.loc.gov/MARC21/slim">
  <record>
    <leader>00000nam a2200000 a 4500</leader>
    <controlfield tag="008">230626s2023    xx            000 0 eng d</controlfield>
    <datafield tag="245" ind1="1" ind2="0"><subfield code="a">A Work</subfield></datafield>
"""
FOOTER = """\
  </record>
</collection>
"""


def record(*lines: str) -> str:
    return HEADER + "".join(lines) + FOOTER


def datafield(tag: str, *subfields: tuple[str, str]) -> str:
    body = "".join(f'<subfield code="{code}">{value}</subfield>' for code, value in subfields)
    return f'    <datafield tag="{tag}" ind1=" " ind2=" ">{body}</datafield>\n'


@pytest.mark.parametrize("code,csl", sorted(_LANGUAGES.items()))
def test_every_language_code_becomes_its_csl_tag(code: str, csl: str) -> None:
    entries, _ = entries_from_text(record(datafield("041", ("a", code))))
    assert entries[0].fields["language"] == csl


@pytest.mark.parametrize("tag", sorted(_MAPPED_TAGS))
def test_every_mapped_tag_is_imported_without_a_report_line(tag: str) -> None:
    if tag == "008":
        _, warnings = entries_from_text(record())
    else:
        _, warnings = entries_from_text(record(datafield(tag, ("a", "x"))))
    assert not any(tag in warning for warning in warnings)


@pytest.mark.parametrize("tag", ["999", "246"])
def test_a_tag_outside_the_set_is_named_once_in_the_report(tag: str) -> None:
    _, warnings = entries_from_text(record(datafield(tag, ("a", "x"))))
    assert any(tag in warning for warning in warnings)
