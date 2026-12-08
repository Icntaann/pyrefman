"""The BibTeX tables as agreed.

Frozen once from the source, so a row that changes there fails here. That is the
point: a table edit is a contract edit and must show up in the diff.
"""

from __future__ import annotations

from pyrefman_bibtex.mapping import BIBTEX_TO_CSL, CSL_TO_BIBTEX, FIELD_SPECS


def test_the_type_table_is_the_agreed_mapping() -> None:
    assert dict(BIBTEX_TO_CSL) == {
        "unpublished": "manuscript",
        "thesis": "thesis",
        "techreport": "report",
        "software": "software",
        "report": "report",
        "proceedings": "book",
        "phdthesis": "thesis",
        "periodical": "periodical",
        "patent": "patent",
        "online": "webpage",
        "misc": "article",
        "mastersthesis": "thesis",
        "manual": "report",
        "conference": "paper-conference",
        "inproceedings": "paper-conference",
        "incollection": "chapter",
        "inbook": "chapter",
        "booklet": "pamphlet",
        "book": "book",
        "article": "article-journal",
    }


def test_the_export_type_table_is_the_agreed_mapping() -> None:
    assert dict(CSL_TO_BIBTEX) == {
        "manuscript": "unpublished",
        "thesis": "thesis",
        "software": "software",
        "report": "report",
        "periodical": "periodical",
        "patent": "patent",
        "webpage": "online",
        "paper-conference": "inproceedings",
        "chapter": "inbook",
        "pamphlet": "booklet",
        "book": "book",
        "article": "article",
        "article-journal": "article",
    }


def test_the_field_table_is_the_agreed_mapping() -> None:
    assert [(s.csl, s.biblatex, list(s.reads)) for s in FIELD_SPECS] == [
        ("edition", "edition", []),
        ("collection-title", "series", []),
        ("DOI", "doi", []),
        ("ISBN", "isbn", []),
        ("ISSN", "issn", []),
        ("volume", "volume", []),
        ("issue", "number", []),
        ("page", "pages", []),
        ("number-of-pages", "pagetotal", []),
        ("URL", "url", []),
        ("abstract", "abstract", []),
        ("keyword", "keywords", []),
        ("language", "language", []),
        ("note", "note", []),
        ("version", "version", []),
        ("title-short", "shorttitle", []),
        ("publisher", "publisher", ["publisher", "institution"]),
        ("publisher-place", "location", ["address", "location"]),
        ("container-title", "booktitle", ["journal", "journaltitle", "booktitle"]),
    ]


def test_no_spelling_serves_two_csl_fields() -> None:
    spellings = [spelling for spec in FIELD_SPECS for spelling in (spec.reads or (spec.biblatex,))]
    assert len(spellings) == len(set(spellings))
