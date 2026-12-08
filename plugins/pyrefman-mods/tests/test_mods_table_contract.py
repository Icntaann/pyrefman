"""The MODS tables as agreed.

Frozen once from the source, so a row that changes there fails here. That is the
point: a table edit is a contract edit and must show up in the diff.
"""

from __future__ import annotations

from pyrefman_mods import (
    _CONTAINER_TYPES,
    _GENRE_TYPES,
    _HOST_GENRES,
    _IDENTIFIERS,
    _RESOURCE_TYPES,
    _ROLES,
    _TYPE_GENRES,
    _TYPE_RESOURCES,
)


def test_the_genre_table_is_the_agreed_mapping() -> None:
    assert dict(_GENRE_TYPES) == {
        "article": "article",
        "journalarticle": "article-journal",
        "journal article": "article-journal",
        "academic journal": "article-journal",
        "newspaper article": "article-newspaper",
        "conference publication": "paper-conference",
        "conference paper": "paper-conference",
        "conference": "paper-conference",
        "proceedings": "paper-conference",
        "book": "book",
        "book chapter": "chapter",
        "chapter": "chapter",
        "thesis": "thesis",
        "dissertation": "thesis",
        "report": "report",
        "preprint": "article",
        "software": "software",
        "dataset": "dataset",
        "webpage": "webpage",
        "website": "webpage",
        "map": "map",
        "photograph": "graphic",
    }


def test_the_resource_table_is_the_agreed_mapping() -> None:
    assert dict(_RESOURCE_TYPES) == {
        "software, multimedia": "software",
        "still image": "graphic",
        "moving image": "motion_picture",
        "cartographic": "map",
        "notated music": "musical_score",
    }


def test_the_container_table_is_the_agreed_mapping() -> None:
    assert dict(_CONTAINER_TYPES) == {
        "periodical": "article-journal",
        "journal": "article-journal",
        "academic journal": "article-journal",
        "newspaper": "article-newspaper",
        "book": "chapter",
        "proceedings": "paper-conference",
        "conference publication": "paper-conference",
    }


def test_the_role_table_is_the_agreed_mapping() -> None:
    assert dict(_ROLES) == {"aut": "author", "cre": "author", "edt": "editor"}


def test_the_identifier_table_is_the_agreed_mapping() -> None:
    assert dict(_IDENTIFIERS) == {"doi": "DOI", "isbn": "ISBN", "issn": "ISSN"}


def test_the_export_genre_table_is_the_agreed_mapping() -> None:
    assert dict(_TYPE_GENRES) == {
        "article": "article",
        "article-journal": "journalArticle",
        "article-newspaper": "newspaper article",
        "paper-conference": "conference publication",
        "book": "book",
        "chapter": "chapter",
        "thesis": "thesis",
        "report": "report",
        "software": "software",
        "dataset": "dataset",
        "webpage": "webpage",
        "map": "map",
        "graphic": "photograph",
    }


def test_the_export_resource_table_is_the_agreed_mapping() -> None:
    assert dict(_TYPE_RESOURCES) == {
        "motion_picture": "moving image",
        "musical_score": "notated music",
    }


def test_the_host_genre_table_is_the_agreed_mapping() -> None:
    assert dict(_HOST_GENRES) == {
        "article-journal": "periodical",
        "article-newspaper": "newspaper",
        "chapter": "book",
        "paper-conference": "proceedings",
    }
