"""The PMID kind claims a prefixed id or a PubMed URL, never bare digits."""

from __future__ import annotations

import pytest
from pyrefman_pubmed import PubmedKind

from pyrefman.core.resolution import Identifier, find_identifiers
from pyrefman.plugins import Registry


def parse(text: str) -> Identifier | None:
    registry = Registry()
    registry.register("identifiers", PubmedKind())
    return Identifier.parse(text, registry=registry)


@pytest.mark.parametrize(
    "text",
    [
        "pmid:12345",
        "PMID:12345",
        "Pmid: 12345",
        "https://pubmed.ncbi.nlm.nih.gov/12345/",
        "https://pubmed.ncbi.nlm.nih.gov/12345",
        "pubmed.ncbi.nlm.nih.gov/12345/",
        "www.ncbi.nlm.nih.gov/pubmed/12345",
        "https://www.ncbi.nlm.nih.gov/pubmed/12345",
        "http://www.ncbi.nlm.nih.gov/pubmed/12345",
    ],
)
def test_a_spelling_parses_to_the_pmid(text: str) -> None:
    assert parse(text) == Identifier(scheme="pmid", value="12345")


def test_the_value_is_the_digits_without_the_url_or_prefix() -> None:
    parsed = parse("https://www.ncbi.nlm.nih.gov/pubmed/22664220")

    assert parsed == Identifier(scheme="pmid", value="22664220")


@pytest.mark.parametrize("text", ["12345", "22664220", "pmid:", "pmid:abc", "pmid:0"])
def test_a_bare_number_or_invalid_value_is_not_claimed(text: str) -> None:
    assert parse(text) is None


def test_a_search_url_is_not_an_identifier() -> None:
    assert parse("https://pubmed.ncbi.nlm.nih.gov/?term=12345") is None


@pytest.mark.parametrize(
    "text",
    [
        "pmid:123456789",
        "https://pubmed.ncbi.nlm.nih.gov/123456789/",
        "https://www.ncbi.nlm.nih.gov/pubmed/123456789",
    ],
)
def test_a_nine_digit_value_is_refused_not_truncated(text: str) -> None:
    registry = Registry()
    registry.register("identifiers", PubmedKind())

    assert find_identifiers(text, registry=registry) == []


def test_a_text_scan_finds_a_prefixed_pmid_but_not_a_bare_number() -> None:
    registry = Registry()
    registry.register("identifiers", PubmedKind())

    found = find_identifiers("See pmid:22664220, page 12345.", registry=registry)

    assert found == [Identifier(scheme="pmid", value="22664220")]
