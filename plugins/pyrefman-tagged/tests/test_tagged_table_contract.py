"""The tagged-text tables as agreed.

Frozen once from the source, so a row that changes there fails here. That is the
point: a table edit is a contract edit and must show up in the diff.
"""

from __future__ import annotations

from pyrefman_tagged.dialect import _ISI_TYPES, _REFER_TYPES, ISI, REFER
from pyrefman_tagged.ovid import _TYPE_NAMES as _OVID_TYPES
from pyrefman_tagged.ovid import OVID
from pyrefman_tagged.refworks import _REFWORKS_TYPES, REFWORKS


def test_the_isi_type_table_is_the_agreed_mapping() -> None:
    assert dict(_ISI_TYPES) == {
        "j": "article-journal",
        "b": "book",
        "s": "book",
        "p": "patent",
        "jour": "article-journal",
        "conf": "paper-conference",
        "conv": "paper-conference",
        "proceedings paper": "paper-conference",
        "conference paper": "paper-conference",
        "article": "article-journal",
        "journal paper": "article-journal",
        "review": "article-journal",
        "book": "book",
        "book chapter": "chapter",
        "thesis": "thesis",
        "patent": "patent",
        "editorial material": "article-journal",
        "letter": "article-journal",
        "meeting abstract": "article-journal",
        "correction": "article-journal",
        "erratum": "article-journal",
        "news item": "article-journal",
    }


def test_the_refer_type_table_is_the_agreed_mapping() -> None:
    assert dict(_REFER_TYPES) == {
        "ancient text": "book",
        "artwork": "graphic",
        "audio": "song",
        "audiovisual material": "motion_picture",
        "bill": "legislation",
        "book": "book",
        "book section": "chapter",
        "case": "legal_case",
        "chart or table": "graphic",
        "classical work": "book",
        "computer program": "software",
        "conference paper": "paper-conference",
        "conference proceedings": "paper-conference",
        "dictionary": "entry-dictionary",
        "dictionary entry": "entry-dictionary",
        "edited book": "book",
        "electronic article": "article-journal",
        "electronic book": "book",
        "electronic source": "webpage",
        "encyclopedia": "entry-encyclopedia",
        "encyclopedia article": "entry-encyclopedia",
        "equation": "graphic",
        "figure": "graphic",
        "film or broadcast": "motion_picture",
        "generic": "article",
        "government document": "document",
        "grant": "document",
        "hearing": "hearing",
        "interview": "personal_communication",
        "journal article": "article-journal",
        "legal rule or regulation": "legislation",
        "letter": "personal_communication",
        "magazine article": "article-magazine",
        "manuscript": "manuscript",
        "map": "map",
        "newspaper article": "article-newspaper",
        "online database": "webpage",
        "online multimedia": "webpage",
        "patent": "patent",
        "personal communication": "personal_communication",
        "presentation": "report",
        "report": "report",
        "statute": "legislation",
        "thesis": "thesis",
        "unpublished work": "manuscript",
        "web page": "webpage",
    }


def test_the_refworks_type_table_is_the_agreed_mapping() -> None:
    assert dict(_REFWORKS_TYPES) == {
        "abstract": "article-journal",
        "artwork": "graphic",
        "bills": "bill",
        "book, edited": "book",
        "book, section": "chapter",
        "book, whole": "book",
        "case": "legal_case",
        "computer program": "software",
        "conference proceedings": "paper-conference",
        "court decisions": "legal_case",
        "dissertation": "thesis",
        "dvd": "motion_picture",
        "grant": "report",
        "hearing": "hearing",
        "journal article": "article-journal",
        "journal, electronic": "article-journal",
        "laws": "legislation",
        "magazine article": "article-magazine",
        "manuscript": "manuscript",
        "map": "map",
        "monograph": "book",
        "motion picture": "motion_picture",
        "music score": "musical_score",
        "newspaper article": "article-newspaper",
        "online discussion forum": "post",
        "patent": "patent",
        "personal communication": "personal_communication",
        "report": "report",
        "resolutions": "bill",
        "sound recording": "song",
        "statutes": "legislation",
        "thesis": "thesis",
        "thesis, unpublished": "thesis",
        "unpublished material": "manuscript",
        "video": "motion_picture",
        "web page": "webpage",
        "generic": "article",
    }


def test_the_ovid_type_table_is_the_agreed_mapping() -> None:
    assert dict(_OVID_TYPES) == {
        "book": "book",
        "book chapter": "chapter",
        "chapter": "chapter",
        "conference paper": "paper-conference",
        "conference proceedings": "paper-conference",
        "dissertation": "thesis",
        "journal": "article-journal",
        "journal article": "article-journal",
        "newspaper article": "article-newspaper",
        "report": "report",
        "technical report": "report",
        "thesis": "thesis",
        "web page": "webpage",
    }


def test_the_isi_field_table_is_the_agreed_mapping() -> None:
    assert dict(ISI.fields) == {
        "TI": "title",
        "SO": "container-title",
        "JA": "container-title",
        "JI": "container-title-short",
        "J9": "container-title-short",
        "VL": "volume",
        "IS": "issue",
        "PU": "publisher",
        "PI": "publisher-place",
        "SN": "ISSN",
        "LA": "language",
        "AB": "abstract",
    }


def test_the_refer_field_table_is_the_agreed_mapping() -> None:
    assert dict(REFER.fields) == {
        "T": "title",
        "J": "container-title",
        "B": "container-title",
        "V": "volume",
        "N": "issue",
        "U": "URL",
        "X": "abstract",
    }


def test_the_refworks_field_table_is_the_agreed_mapping() -> None:
    assert dict(REFWORKS.fields) == {
        "T1": "title",
        "JF": "container-title",
        "T2": "container-title",
        "JO": "container-title-short",
        "ST": "title-short",
        "VO": "volume",
        "IS": "issue",
        "PB": "publisher",
        "PP": "publisher-place",
        "ED": "edition",
        "SN": "ISSN",
        "LA": "language",
        "AB": "abstract",
        "NO": "note",
        "UL": "URL",
    }


def test_the_ovid_field_table_is_the_agreed_mapping() -> None:
    assert dict(OVID.fields) == {
        "Title": "title",
        "Chapter Title": "title",
        "Source": "container-title",
        "Abstract": "abstract",
        "Language": "language",
        "ISSN": "ISSN",
        "Publisher": "publisher",
        "Place": "publisher-place",
        "URL": "URL",
        "Volume": "volume",
        "Issue": "issue",
        "Pages": "page",
    }
