"""The Wikidata claim table as agreed.

Frozen once from the source, so a row that changes there fails here. That is the point: a
row edit is a contract edit and must show up in the diff.
"""

from __future__ import annotations

from pyrefman_wikipedia import CLAIMS, WORK


def test_the_claim_table_is_the_agreed_mapping() -> None:
    assert CLAIMS == {
        "title": "P1476",
        "author": "P50",
        "publisher": "P123",
        "issued": "P577",
        "number-of-pages": "P1104",
        "ISBN": "P212",
        "ISBN-10": "P957",
    }


def test_the_work_claim_is_the_agreed_property() -> None:
    assert WORK == "P629"
