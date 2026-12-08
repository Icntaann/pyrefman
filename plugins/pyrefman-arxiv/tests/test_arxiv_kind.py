"""The package owns the arXiv kind, so the installation recognises arXiv ids on its own."""

from __future__ import annotations

import pytest
from pyrefman_arxiv import arxiv_kind

from pyrefman.core.resolution import Identifier, find_identifiers
from pyrefman.plugins import Registry

#: One new-style work, however a caller spells it: the prefix, an abs or pdf URL, the bare
#: id, and any of them with the version suffix arXiv appends.
NEW_STYLE = [
    "arxiv:2101.00001",
    "arXiv:2101.00001v2",
    "https://arxiv.org/abs/2101.00001",
    "http://arxiv.org/abs/2101.00001v3",
    "https://www.arxiv.org/abs/2101.00001v2",
    "https://arxiv.org/pdf/2101.00001",
    "https://arxiv.org/pdf/2101.00001v2.pdf",
    "2101.00001",
    "2101.00001v2",
]

#: The pre-2007 form, which the core accepted before this package owned the kind.
OLD_STYLE = [
    "arxiv:hep-th/9901001",
    "https://arxiv.org/abs/hep-th/9901001v2",
    "hep-th/9901001",
]


def test_the_installed_package_registers_its_kind_without_another_call() -> None:
    registry = Registry().discover()

    assert registry.identifiers["arxiv"].scheme == "arxiv"


@pytest.mark.parametrize("spelling", NEW_STYLE)
def test_a_new_style_spelling_parses_to_its_bare_identifier(spelling: str) -> None:
    assert Identifier.parse(spelling) == Identifier(scheme="arxiv", value="2101.00001")


@pytest.mark.parametrize("spelling", OLD_STYLE)
def test_an_old_style_spelling_parses_to_its_bare_identifier(spelling: str) -> None:
    assert Identifier.parse(spelling) == Identifier(scheme="arxiv", value="hep-th/9901001")


def test_a_value_of_another_scheme_is_not_claimed() -> None:
    registry = Registry()
    registry.register("identifiers", arxiv_kind())

    assert Identifier.parse("doi:10.1234/Widgets", registry=registry) is None
    assert Identifier.parse("978-0-306-40615-7", registry=registry) is None


def test_find_identifiers_reports_a_url_once_rather_than_its_parts() -> None:
    registry = Registry()
    registry.register("identifiers", arxiv_kind())
    text = "See https://arxiv.org/abs/2101.00001v2 and arXiv:hep-th/9901001."

    found = find_identifiers(text, registry=registry)

    assert found == [
        Identifier(scheme="arxiv", value="2101.00001"),
        Identifier(scheme="arxiv", value="hep-th/9901001"),
    ]


def test_a_doi_suffix_that_looks_like_an_id_is_not_found() -> None:
    registry = Registry()
    registry.register("identifiers", arxiv_kind())

    found = find_identifiers("doi:10.1234/2101.00002", registry=registry)

    assert found == []
