"""The EndNote tables as agreed.

Frozen once from the source, so a row that changes there fails here. That is the
point: a table edit is a contract edit and must show up in the diff.
"""

from __future__ import annotations

from pyrefman_endnote.export import _REF_TYPES
from pyrefman_endnote.tagged import _SINGLE_FIELDS, _TYPE_NAMES
from pyrefman_endnote.xml import _REF_TYPE_NAMES, _REF_TYPE_NUMBERS


def test_the_tagged_type_table_is_the_agreed_mapping() -> None:
    assert dict(_TYPE_NAMES) == {
        "artwork": "graphic",
        "book": "book",
        "book section": "chapter",
        "conference": "paper-conference",
        "conference paper": "paper-conference",
        "conference proceedings": "paper-conference",
        "dataset": "dataset",
        "edited book": "book",
        "electronic article": "article-journal",
        "electronic book": "book",
        "electronic book section": "chapter",
        "film or broadcast": "motion_picture",
        "generic": "article",
        "journal": "article-journal",
        "journal article": "article-journal",
        "magazine article": "article-magazine",
        "manuscript": "manuscript",
        "map": "map",
        "newspaper article": "article-newspaper",
        "patent": "patent",
        "personal communication": "personal_communication",
        "report": "report",
        "review": "article-journal",
        "thesis": "thesis",
        "unpublished work": "manuscript",
        "web page": "webpage",
    }


def test_the_tagged_field_table_is_the_agreed_mapping() -> None:
    assert dict(_SINGLE_FIELDS) == {
        "T": "title",
        "J": "container-title",
        "V": "volume",
        "N": "issue",
        "P": "page",
        "U": "URL",
        "X": "abstract",
        "I": "publisher",
        "C": "publisher-place",
    }


def test_the_xml_type_table_is_the_agreed_mapping() -> None:
    assert dict(_REF_TYPE_NAMES) == {
        "artwork": "graphic",
        "book": "book",
        "book section": "chapter",
        "conference paper": "paper-conference",
        "conference proceedings": "paper-conference",
        "dataset": "dataset",
        "edited book": "book",
        "electronic article": "article-journal",
        "electronic book": "book",
        "electronic book section": "chapter",
        "generic": "article",
        "journal article": "article-journal",
        "magazine article": "article-magazine",
        "manuscript": "manuscript",
        "map": "map",
        "newspaper article": "article-newspaper",
        "patent": "patent",
        "report": "report",
        "thesis": "thesis",
        "unpublished work": "manuscript",
        "web page": "webpage",
    }


def test_the_xml_type_number_table_is_the_agreed_mapping() -> None:
    assert dict(_REF_TYPE_NUMBERS) == {
        "2": "graphic",
        "3": "motion_picture",
        "4": "bill",
        "5": "chapter",
        "6": "book",
        "7": "legal_case",
        "8": "book",
        "9": "software",
        "10": "paper-conference",
        "12": "webpage",
        "13": "document",
        "14": "hearing",
        "17": "article-journal",
        "19": "article-magazine",
        "20": "map",
        "21": "motion_picture",
        "23": "article-newspaper",
        "24": "manuscript",
        "25": "patent",
        "26": "personal_communication",
        "27": "report",
        "28": "book",
        "31": "legislation",
        "32": "thesis",
        "34": "manuscript",
        "36": "manuscript",
        "37": "graphic",
        "38": "graphic",
        "39": "graphic",
        "43": "article-journal",
        "44": "book",
        "45": "webpage",
        "46": "bill",
        "47": "paper-conference",
        "48": "webpage",
        "49": "book",
        "50": "report",
        "51": "book",
        "52": "entry-dictionary",
        "53": "entry-encyclopedia",
        "54": "report",
        "55": "webpage",
        "56": "post-weblog",
        "57": "book",
        "58": "report",
        "59": "report",
        "60": "chapter",
        "61": "musical_score",
    }


def test_the_export_type_table_is_the_agreed_mapping() -> None:
    assert dict(_REF_TYPES) == {
        "article": ("Generic", ""),
        "article-journal": ("Journal Article", "17"),
        "article-magazine": ("Magazine Article", "19"),
        "article-newspaper": ("Newspaper Article", "23"),
        "book": ("Book", "6"),
        "chapter": ("Book Section", "5"),
        "dataset": ("Dataset", ""),
        "graphic": ("Artwork", "2"),
        "manuscript": ("Manuscript", "24"),
        "map": ("Map", "20"),
        "paper-conference": ("Conference Paper", "10"),
        "patent": ("Patent", "25"),
        "report": ("Report", "27"),
        "thesis": ("Thesis", "32"),
        "webpage": ("Web Page", "12"),
    }


def test_no_tag_serves_two_csl_fields() -> None:
    assert len(_SINGLE_FIELDS) == len(set(_SINGLE_FIELDS.values()))
