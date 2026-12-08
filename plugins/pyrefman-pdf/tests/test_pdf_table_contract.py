"""The PDF tables as agreed.

Frozen once from the source, so a row that changes there fails here. That is the point:
a table edit is a contract edit and must show up in the diff.
"""

from __future__ import annotations

from pyrefman_pdf import ADOPTED_SCHEMES, REFERENCES_HEADINGS, SCHEME_SLOTS


def test_the_adopted_schemes_are_the_agreed_set() -> None:
    assert ADOPTED_SCHEMES == frozenset({"arxiv", "doi", "isbn"})


def test_the_scheme_slots_are_the_agreed_mapping() -> None:
    assert dict(SCHEME_SLOTS) == {
        "arxiv": "custom.identifiers.arxiv",
        "doi": "DOI",
        "isbn": "ISBN",
    }


def test_the_references_headings_are_the_agreed_set() -> None:
    assert REFERENCES_HEADINGS == frozenset(
        {
            # English
            "references",
            "reference",
            "references cited",
            "literature cited",
            "works cited",
            "bibliography",
            "bibliographies",
            "further reading",
            "notes and references",
            "references and notes",
            # German
            "literaturverzeichnis",
            "literatur",
            "literaturangaben",
            "literaturliste",
            "quellen",
            "quellenverzeichnis",
            "verwendete literatur",
            # Romance and Dutch
            "bibliographie",
            "références",
            "referencias",
            "bibliografía",
            "bibliografia",
            "riferimenti",
            "referenties",
            "literatuurlijst",
            "referências",
        }
    )
