"""The BIBFRAME tables as agreed.

Frozen once from the source, so a row that changes there fails here. That is the
point: a table edit is a contract edit and must show up in the diff.
"""

from __future__ import annotations

from pyrefman_bibframe import _IDENTIFIERS, _ROLE_CODES, _ROLES


def test_the_role_table_is_the_agreed_mapping() -> None:
    assert dict(_ROLES) == {"aut": "author", "cre": "author", "edt": "editor"}


def test_the_identifier_table_is_the_agreed_mapping() -> None:
    assert dict(_IDENTIFIERS) == {"Isbn": "ISBN", "Issn": "ISSN", "Doi": "DOI"}


def test_the_export_role_table_is_the_agreed_mapping() -> None:
    assert dict(_ROLE_CODES) == {"author": "aut", "editor": "edt"}
