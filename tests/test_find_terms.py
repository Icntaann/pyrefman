"""A bare word finds a record, and the exact hit leads.

The subject is ``ReferenceManager.find`` with a term: what a word reaches, which records
come back, and in what order. Every case runs through the façade against a temporary
library and asserts on the values it returns.
"""

from __future__ import annotations

from pathlib import Path

from pyrefman import MatchAll, Reference, ReferenceManager
from pyrefman.plugins import Registry


def library(tmp_path: Path) -> ReferenceManager:
    return ReferenceManager(tmp_path / "library", registry=Registry())


def keys(found: list) -> list[str]:
    return [reference.citation_key for reference in found]


def test_a_bare_word_finds_a_title_without_its_accents(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add({"title": "Müller"}, type="article-journal", key="accent-1986")

    assert keys(manager.find("muller")) == ["accent-1986"]
    assert keys(manager.find("MÜLLER")) == ["accent-1986"]


def test_a_bare_word_reaches_every_way_a_record_is_named(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add(
        {
            "title": "Something else entirely",
            "author": [
                {"family": "Smith", "given": "Jane"},
                {"literal": "European Space Agency"},
            ],
            "DOI": "10.1000/widget",
            "ISBN": "978-3-16-148410-0",
        },
        type="article-journal",
        key="smith2020",
    )
    manager.rename("smith2020", "smith-widgets-2020")

    for word in (
        "smith-widgets-2020",
        "smith2020",
        "Smith",
        "jane",
        "European Space Agency",
        "10.1000/widget",
        "978-3-16-148410-0",
    ):
        assert keys(manager.find(word)) == ["smith-widgets-2020"], word


def test_a_key_prefix_comes_after_a_title_that_equals_the_word(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add({"title": "Elsewhere"}, type="article-journal", key="smithson2020")
    manager.add({"title": "Smith"}, type="article-journal", key="title-owns-the-word")

    assert keys(manager.find("smith")) == ["title-owns-the-word", "smithson2020"]


def test_an_identifier_containment_comes_after_a_title_that_equals_the_word(
    tmp_path: Path,
) -> None:
    manager = library(tmp_path)
    manager.add({"title": "Unrelated", "DOI": "10.1000/xyz"}, key="with-doi")
    manager.add({"title": "xyz"}, key="title-owns-the-word")

    assert keys(manager.find("xyz")) == ["title-owns-the-word", "with-doi"]


def test_a_bare_word_does_not_reach_a_field_the_glossary_leaves_out(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add({"title": "Nothing to see", "abstract": "esoteric-token"}, key="hidden")

    assert keys(manager.find("abstract:esoteric-token")) == ["hidden"]
    assert keys(manager.find("esoteric-token")) == []


def test_an_exact_key_puts_its_record_before_a_title_that_contains_the_word(
    tmp_path: Path,
) -> None:
    manager = library(tmp_path)
    manager.add({"title": "Elsewhere"}, type="article-journal", key="smith2020")
    manager.add({"title": "smith2020 reconsidered"}, type="article-journal", key="title-mentions")

    assert keys(manager.find("smith2020")) == ["smith2020", "title-mentions"]


def test_an_exact_identifier_puts_its_record_first(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add({"title": "Unrelated", "DOI": "10.1000/xyz"}, key="with-doi")
    manager.add({"title": "10.1000/xyz revisited"}, key="title-mentions")

    assert keys(manager.find("10.1000/xyz")) == ["with-doi", "title-mentions"]


def test_the_empty_query_returns_the_whole_library_in_citation_key_order(tmp_path: Path) -> None:
    manager = library(tmp_path)
    for key, title in (("beta", "Beta"), ("alpha", "Alpha"), ("gamma", "Gamma")):
        manager.add({"title": title}, key=key)

    listed = manager.find("")

    assert keys(listed) == ["alpha", "beta", "gamma"]
    assert keys(manager.find("")) == keys(listed), "two calls agree"


def test_the_query_that_matches_everything_returns_the_same_list(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add({"title": "Only one"}, key="only")

    assert manager.find(MatchAll()) == manager.find("")


def test_a_record_is_found_by_its_accented_title_its_umlaut_name_and_its_doi(
    tmp_path: Path,
) -> None:
    manager = library(tmp_path)
    manager.add(
        {
            "title": "Über Größen",
            "author": [{"family": "Müller", "given": "Jürgen"}],
            "DOI": "10.1000/über",
        },
        type="article-journal",
        key="drei-1986",
    )

    assert keys(manager.find("uber grossen")) == ["drei-1986"]
    assert keys(manager.find("muller")) == ["drei-1986"]
    assert keys(manager.find("10.1000/UBER")) == ["drei-1986"]


def test_a_reference_no_longer_answers_a_query_by_itself() -> None:
    assert hasattr(Reference, "matches") is False
