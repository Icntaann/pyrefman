"""The Refer tag table, one row at a time, through the shared parser."""

from __future__ import annotations

import pytest
from pyrefman_tagged.dialect import REFER
from pyrefman_tagged.refer import entries_from_text


@pytest.mark.parametrize(("tag", "csl_field"), sorted(REFER.fields.items()))
def test_every_refer_field_row_imports_its_csl_field(tag: str, csl_field: str) -> None:
    if tag == REFER.title_tag:
        body = f"%0 Journal Article\n%{tag} the value\n"
    else:
        body = f"%0 Journal Article\n%T A record\n%{tag} the value\n"

    entries, warnings = entries_from_text(body)

    assert warnings == []
    assert entries[0].fields[csl_field] == "the value"
