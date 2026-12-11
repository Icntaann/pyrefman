"""Queries combine, and the order they come back in is the whole answer.

The subject is a query as an algebra — ``or``, ``not`` and a leading ``-`` beside the
conjunction the grammar already had, with parentheses deciding what groups — and the rank
that orders what matches. Every case runs through ``ReferenceManager.find`` against a
temporary library and asserts the keys it returns, in the order it returns them.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pyrefman import Query, ReferenceManager
from pyrefman.core.query import QuerySyntaxError
from pyrefman.plugins import Registry


def library(tmp_path: Path) -> ReferenceManager:
    return ReferenceManager(tmp_path / "library", registry=Registry())


def keys(found: list) -> list[str]:
    return [reference.citation_key for reference in found]


def test_a_disjunction_is_the_union_of_its_sides(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add({"title": "One", "author": [{"family": "Smith"}]}, key="b-smith")
    manager.add({"title": "Two", "author": [{"family": "Jones"}]}, key="c-jones")
    manager.add({"title": "Three", "author": [{"family": "Brown"}]}, key="a-brown")

    assert keys(manager.find("author:smith or author:jones")) == ["b-smith", "c-jones"]


def test_a_record_that_matches_both_sides_appears_once(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add(
        {"title": "Both", "author": [{"family": "Smith"}, {"family": "Jones"}]},
        key="both",
    )
    manager.add({"title": "One", "author": [{"family": "Smith"}]}, key="smith-only")

    assert keys(manager.find("author:smith or author:jones")) == ["both", "smith-only"]


def test_not_and_a_leading_minus_are_one_way_to_say_no(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add({"title": "Filed"}, key="alpha", collections=["Archiv"])
    manager.add({"title": "Elsewhere"}, key="beta")
    manager.add({"title": "Also elsewhere"}, key="gamma")

    written = keys(manager.find("not collection:Archiv"))
    dashed = keys(manager.find("-collection:Archiv"))

    assert written == ["beta", "gamma"]
    assert dashed == written


def test_a_negation_is_the_complement_inside_a_conjunction(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add({"title": "Smith filed"}, key="alpha", collections=["Archiv"])
    manager.add({"title": "Nothing to do with it"}, key="beta")
    manager.add({"title": "Smith loose", "author": [{"family": "Smith"}]}, key="gamma")

    assert keys(manager.find("author:smith not collection:Archiv")) == ["gamma"]


def test_adjacent_words_are_a_conjunction(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add(
        {"title": "Smith on widgets", "author": [{"family": "Smith"}]},
        key="smith",
        collections=["Widgets"],
    )
    manager.add({"title": "Smith on gadgets", "author": [{"family": "Smith"}]}, key="smith")

    assert keys(manager.find("author:smith collection:Widgets")) == ["smith"]


def test_parentheses_keep_the_grouping_they_are_written_with(tmp_path: Path) -> None:
    manager = library(tmp_path)
    for family, year in (("Smith", 2005), ("Smith", 2015), ("Jones", 2015), ("Jones", 2005)):
        manager.add(
            {
                "title": f"{family} at the boundary in {year}",
                "author": [{"family": family}],
                "issued": {"date-parts": [[year]]},
            },
            key=f"{family.casefold()}-{year}",
        )

    found = manager.find("(author:smith or author:jones) and issued:>=2010 and title:boundary")

    # The grouping decides: without the parentheses ``and`` would bind the year to one
    # side alone, and both 2005 records would come back.
    assert sorted(keys(found)) == ["jones-2015", "smith-2015"]


@pytest.mark.parametrize(
    "text",
    ["or author:smith", "author:smith or", "and author:smith", "author:smith and", "()"],
)
def test_a_dangling_connective_or_an_empty_group_is_a_syntax_error(
    tmp_path: Path, text: str
) -> None:
    manager = library(tmp_path)
    manager.add({"title": "On Widgets"}, key="smith2020")

    with pytest.raises(QuerySyntaxError):
        manager.find(text)


def test_a_query_built_in_code_and_written_as_text_find_the_same_order(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add(
        {"title": "One", "author": [{"family": "Smith"}], "issued": {"date-parts": [[2015]]}},
        key="smith-2015",
    )
    manager.add(
        {"title": "Two", "author": [{"family": "Jones"}], "issued": {"date-parts": [[2015]]}},
        key="jones-2015",
    )
    manager.add(
        {"title": "Three", "author": [{"family": "Smith"}], "issued": {"date-parts": [[2005]]}},
        key="smith-2005",
    )

    built = Query.field("author", value="smith") & Query.field("issued", ">=", "2010")
    from_text = manager.find("author:smith issued:>=2010")

    assert keys(from_text) == ["smith-2015"]
    assert keys(manager.find(built)) == keys(from_text)


def test_a_collection_built_in_code_finds_what_the_text_form_finds(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add({"title": "Parent"}, key="parent", collections=["Konferenzen"])
    manager.add({"title": "Child"}, key="child", collections=["Konferenzen/2024"])
    manager.add({"title": "Namesake"}, key="namesake", collections=["Konferenzen2"])

    built = Query.collection("Konferenzen")

    assert keys(manager.find(built)) == ["parent", "child"]
    assert keys(manager.find(built)) == keys(manager.find("collection:Konferenzen"))
    assert str(built) == "collection:Konferenzen"


def test_an_exact_key_leads_even_when_another_record_matches_on_title(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add({"title": "Something else"}, key="z-smith2020")
    manager.add({"title": "smith2020 reconsidered"}, key="a-title-mentions")

    assert keys(manager.find("smith2020")) == ["z-smith2020", "a-title-mentions"]


def test_a_title_only_query_orders_by_citation_key(tmp_path: Path) -> None:
    manager = library(tmp_path)
    for key in ("z-widgets", "a-widgets", "m-widgets"):
        manager.add({"title": f"On {key}"}, key=key)

    assert keys(manager.find("title:widgets")) == ["a-widgets", "m-widgets", "z-widgets"]


def test_the_empty_query_comes_back_in_citation_key_order(tmp_path: Path) -> None:
    manager = library(tmp_path)
    for key in ("beta", "alpha", "gamma"):
        manager.add({"title": key}, key=key)

    assert keys(manager.find("")) == ["alpha", "beta", "gamma"]


def test_two_records_sharing_a_key_are_ordered_by_their_identity(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path / "library", registry=Registry(), unique_keys=False)
    first = manager.add({"title": "Widgets one"}, key="widgets")
    second = manager.add({"title": "Widgets two"}, key="widgets")

    found = manager.find("widgets")

    assert [reference.id for reference in found] == sorted([first.id, second.id])


def test_two_calls_and_a_reopened_library_agree_on_the_order(tmp_path: Path) -> None:
    manager = library(tmp_path)
    for key in ("z-widgets", "a-widgets", "m-widgets", "b-gadgets"):
        manager.add({"title": f"On {key}"}, key=key)

    first = keys(manager.find("widgets"))
    again = keys(manager.find("widgets"))
    reopened = keys(ReferenceManager(tmp_path / "library", registry=Registry()).find("widgets"))

    assert first == ["a-widgets", "m-widgets", "z-widgets"]
    assert again == first
    assert reopened == first
