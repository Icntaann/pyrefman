"""A query written down, and read back to the value it stands for.

The subject is the text form of a :class:`Query <pyrefman.core.query.Query>`: which
operators reach a field, what a value holds, how quoting works, which texts are a mistake,
and whether printing a query and parsing it again gives the same value. Every case runs
through the public entry points, and the field cases compare what two spellings find in a
library rather than what they build.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pyrefman import Query, ReferenceManager
from pyrefman.core.query import And, QuerySyntaxError, parse
from pyrefman.plugins import Registry


def library(tmp_path: Path) -> ReferenceManager:
    return ReferenceManager(tmp_path / "library", registry=Registry())


def keys(found: list) -> list[str]:
    return [reference.citation_key for reference in found]


def test_a_query_syntax_error_is_a_value_error() -> None:
    assert issubclass(QuerySyntaxError, ValueError)


def test_an_empty_value_after_a_field_name_is_a_syntax_error() -> None:
    with pytest.raises(QuerySyntaxError) as raised:
        Query.from_text("author:")

    assert "author" in str(raised.value)


def test_a_dangling_operator_after_a_field_name_is_a_syntax_error() -> None:
    with pytest.raises(QuerySyntaxError) as raised:
        Query.from_text("volume:>=")

    assert ">=" in str(raised.value)


def test_a_quoted_value_is_one_value(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add({"title": "Climate change and policy"}, key="phrase")
    manager.add({"title": "Climate models and change"}, key="apart")

    assert keys(manager.find('title:"climate change"')) == ["phrase"]


def test_an_escaped_quote_survives_the_round_trip() -> None:
    query = parse(r'title:"a \"quoted\" word"')

    assert query == Query.field("title", 'a "quoted" word')
    assert str(query) == r'title:"a \"quoted\" word"'


def test_an_unclosed_quote_is_a_syntax_error() -> None:
    with pytest.raises(QuerySyntaxError) as raised:
        Query.from_text('title:"climate change')

    assert "quote" in str(raised.value)


def test_adjacent_words_are_one_conjunction(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add({"title": "Jane Smith"}, key="jane")
    manager.add({"title": "John Smithson"}, key="john")

    assert keys(manager.find("smith jane")) == ["jane"]


def test_an_explicit_and_is_the_same_query_as_adjacency() -> None:
    assert parse("smith and jane") == parse("smith jane")
    assert parse("smith jane") == And((Query.term("smith"), Query.term("jane")))


def test_a_trailing_and_is_a_syntax_error() -> None:
    with pytest.raises(QuerySyntaxError) as raised:
        Query.from_text("author:smith and")

    assert "and" in str(raised.value)


@pytest.mark.parametrize("text", ["(author:smith", "author:smith)", "(author:smith))"])
def test_an_unbalanced_parenthesis_is_a_syntax_error(text: str) -> None:
    with pytest.raises(QuerySyntaxError) as raised:
        Query.from_text(text)

    assert "parenthes" in str(raised.value)
