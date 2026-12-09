"""Zotero dates read as CSL date parts, case by case.

Every expected value is one of the strings Zotero's own ``dateTest.js`` pins, or a shape
that must stay unread: the reader may not guess between two locales' readings of the same
digits.
"""

from __future__ import annotations

import pytest
from pyrefman_zotero.mapping import date_parts

CASES = [
    ("2021/2026", [[2021], [2026]]),
    ("2020-05-14", [[2020, 5, 14]]),
    ("2015-04", [[2015, 4]]),
    ("2015", [[2015]]),
    ("2016-02-27 22:00:00", [[2016, 2, 27]]),
    ("-0429~", [[-429]]),
    ("June 26, 2010", [[2010, 6, 26]]),
    ("26 June 2010", [[2010, 6, 26]]),
    ("Sep 2010", [[2010, 9]]),
    ("Published in 1999", [[1999]]),
    ("1/1/68", []),
    ("June", []),
    ("", []),
    ("no date here", []),
]


@pytest.mark.parametrize("text,expected", CASES)
def test_a_zotero_date_reads_as_csl_date_parts(text: str, expected: list[list[int]]) -> None:
    assert date_parts(text) == expected
