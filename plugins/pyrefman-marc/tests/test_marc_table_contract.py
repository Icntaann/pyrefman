"""The MARC tables as agreed.

Frozen once from the source, so a row that changes there fails here. That is the
point: a table edit is a contract edit and must show up in the diff.
"""

from __future__ import annotations

from pyrefman_marc import _LANGUAGES, _MAPPED_TAGS


def test_the_language_table_is_the_agreed_mapping() -> None:
    assert dict(_LANGUAGES) == {
        "ara": "ar",
        "chi": "zh",
        "zho": "zh",
        "cze": "cs",
        "ces": "cs",
        "dan": "da",
        "dut": "nl",
        "nld": "nl",
        "eng": "en",
        "fin": "fi",
        "fre": "fr",
        "fra": "fr",
        "ger": "de",
        "deu": "de",
        "gre": "el",
        "ell": "el",
        "heb": "he",
        "hun": "hu",
        "ita": "it",
        "jpn": "ja",
        "kor": "ko",
        "lat": "la",
        "nor": "no",
        "pol": "pl",
        "por": "pt",
        "rus": "ru",
        "spa": "es",
        "swe": "sv",
        "tur": "tr",
    }


def test_the_mapped_tags_are_the_agreed_set() -> None:
    assert sorted(_MAPPED_TAGS) == [
        "008",
        "020",
        "022",
        "041",
        "100",
        "245",
        "260",
        "264",
        "520",
        "700",
        "773",
        "856",
    ]
