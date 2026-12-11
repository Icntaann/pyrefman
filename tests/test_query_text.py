"""A query written down, and read back to the value it stands for.

The subject is the text form of a :class:`Query <pyrefman.core.query.Query>`: which
operators reach a field, what a value holds, how quoting works, which texts are a mistake,
and whether printing a query and parsing it again gives the same value. Every case runs
through the public entry points, and the field cases compare what two spellings find in a
library rather than what they build.
"""

from __future__ import annotations

import random
from pathlib import Path

import pytest

from pyrefman import Query, ReferenceManager
from pyrefman.core.query import FIELDS, And, MatchAll, Not, Or, QuerySyntaxError, fold, parse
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


def test_an_empty_quoted_value_is_a_syntax_error() -> None:
    with pytest.raises(QuerySyntaxError) as raised:
        Query.from_text('author:""')

    assert "author" in str(raised.value)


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


@pytest.mark.parametrize(
    "text", ["(author:smith", "author:smith)", "(author:smith))", "author:smith or jones)"]
)
def test_an_unbalanced_parenthesis_is_a_syntax_error(text: str) -> None:
    with pytest.raises(QuerySyntaxError) as raised:
        Query.from_text(text)

    assert "parenthes" in str(raised.value)


@pytest.mark.parametrize(
    ("operator", "value"),
    [
        ("", "9"),
        ("==", "10"),
        ("^", "9"),
        ("~", "^9$"),
        (">=", "10"),
        ("<=", "9"),
        (">", "9"),
        ("<", "10"),
    ],
)
def test_each_operator_written_in_text_finds_what_the_value_finds(
    tmp_path: Path, operator: str, value: str
) -> None:
    manager = library(tmp_path)
    manager.add({"title": "Nine", "volume": "9"}, key="nine")
    manager.add({"title": "Ten", "volume": "10"}, key="ten")
    manager.add({"title": "Ninety", "volume": "90"}, key="ninety")

    query = Query.field("volume", value, operator)
    from_text = manager.find(str(query))

    assert keys(from_text) == keys(manager.find(query)) != []


def test_equality_matches_one_name_and_a_prefix_matches_its_start(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add({"title": "A", "author": [{"family": "Smith"}]}, key="smith")
    manager.add({"title": "B", "author": [{"family": "Smithson"}]}, key="smithson")

    assert keys(manager.find("author:==smith")) == ["smith"]
    assert keys(manager.find("author:^smi")) == ["smith", "smithson"]


def test_text_that_only_looks_like_a_field_searches_for_itself(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add({"title": "Nature: a review"}, key="nature")
    manager.add({"title": "C++ in practice"}, key="cpp")
    manager.add({"title": "Unrelated", "DOI": "10.1234/x"}, key="doi-record")

    assert keys(manager.find("Nature: a review")) == ["nature"]
    assert keys(manager.find("C++")) == ["cpp"]
    assert keys(manager.find("10.1234/x")) == ["doi-record"]


def test_an_operator_a_field_does_not_admit_is_a_syntax_error() -> None:
    with pytest.raises(QuerySyntaxError) as raised:
        Query.from_text("title:>=2020")

    assert "title" in str(raised.value)


@pytest.mark.parametrize(
    ("text", "canonical"),
    [
        ("", ""),
        ("  smith  ", "smith"),
        ("SMITH", "smith"),
        ("author:smith", "author:smith"),
        ("by:smith", "author:smith"),
        ("year:2020", "issued:2020"),
        ("journal:widgets", "container-title:widgets"),
        ("author:==smith", "author:==smith"),
        ("volume:>=10", "volume:>=10"),
        ('title:"climate change"', 'title:"climate change"'),
        ("author:^smi", "author:^smi"),
        ('"climate change"', '"climate change"'),
        ("(title:smith)", "title:smith"),
        ("smith jane", "jane smith"),
        ("smith and jane", "jane smith"),
        ("(smith jane)", "jane smith"),
        ("nature:", "nature:"),
        ("smith or jane", "jane or smith"),
        ("(smith jane) or brown", "brown or (jane smith)"),
        ("not author:smith", "not author:smith"),
        ("-author:smith", "not author:smith"),
        ("not (smith or jane)", "not (jane or smith)"),
        ("-(smith or jane)", "not (jane or smith)"),
        ("not a not b", "not a not b"),
        ("not not smith", "smith"),
        ("smith not jane", "not jane smith"),
    ],
)
def test_the_canonical_text_is_what_the_parser_reads_back(text: str, canonical: str) -> None:
    query = parse(text)

    assert str(query) == canonical
    assert parse(canonical) == query


def test_the_children_of_a_connective_sit_in_their_canonical_order() -> None:
    smith, jane = Query.term("smith"), Query.term("jane")

    assert smith & jane == jane & smith
    assert smith | jane == jane | smith
    assert parse("smith jane") == parse("jane smith")
    assert parse("smith or jane") == parse("jane or smith")
    assert str(smith & jane) == "jane smith"
    assert str(smith | jane) == "jane or smith"


def test_a_generated_value_that_looks_like_a_field_is_written_quoted() -> None:
    assert str(Query.term("title:smith")) == '"title:smith"'
    assert str(Query.field("volume", ">=9")) == 'volume:">=9"'
    assert str(Query.term("and")) == '"and"'


def test_a_quoted_connective_stays_a_term() -> None:
    assert parse('"and"') == Query.term("and")
    assert parse('"and" smith') == And((Query.term("and"), Query.term("smith")))


def test_a_negation_has_one_spelling_in_the_value() -> None:
    written = parse("not author:smith")
    dashed = parse("-author:smith")

    assert written == dashed == Not(Query.field("author", "smith"))
    assert str(written) == "not author:smith"
    assert str(dashed) == "not author:smith"


def test_a_quoted_minus_is_the_character_and_not_a_negation() -> None:
    assert parse('"-smith"') == Query.term("-smith")
    assert str(Query.term("-smith")) == '"-smith"'


def test_two_negations_cancel() -> None:
    assert ~~Query.term("smith") == Query.term("smith")
    assert parse("not not smith") == Query.term("smith")
    assert parse("not not not smith") == Not(Query.term("smith"))


def test_a_query_conjoined_with_itself_is_that_query() -> None:
    assert Query.term("smith") & Query.term("smith") == Query.term("smith")
    assert parse("smith or smith") == Query.term("smith")


def test_a_nested_conjunction_is_one_conjunction() -> None:
    first, second, third = Query.term("a"), Query.term("b"), Query.term("c")

    assert (first & second) & third == And((first, second, third))
    assert parse("a (b c)") == And((first, second, third))


def test_a_nested_disjunction_is_one_disjunction() -> None:
    first, second, third = Query.term("a"), Query.term("b"), Query.term("c")

    assert (first | second) | third == Or((first, second, third))
    assert parse("a or (b or c)") == Or((first, second, third))


def test_a_group_that_holds_one_query_is_that_query() -> None:
    assert parse("(smith or jane)") == parse("smith or jane")


def test_the_combinators_build_what_the_text_form_builds() -> None:
    smith = Query.field("author", "smith")
    jones = Query.field("author", "jones")

    assert smith | jones == parse("author:smith or author:jones")
    assert ~smith == parse("not author:smith")
    assert smith & ~jones == parse("author:smith not author:jones")


def test_a_query_cannot_be_combined_with_something_that_is_not_one() -> None:
    with pytest.raises(TypeError):
        Query.term("smith") & "jones"
    with pytest.raises(TypeError):
        Query.term("smith") | "jones"


def test_a_negation_of_everything_and_a_disjunction_of_it_are_refused() -> None:
    with pytest.raises(ValueError):
        ~MatchAll()
    with pytest.raises(ValueError):
        MatchAll() | Query.term("smith")


def test_parsing_a_printed_query_gives_the_same_value() -> None:
    queries = [
        Query.term("muller"),
        Query.term("climate change"),
        Query.term("nature:"),
        Query.term("title:smith"),
        Query.term('a "quoted" word'),
        Query.term("back\\slash"),
        Query.term("one and all"),
        Query.field("author", "smith"),
        Query.field("title", "climate change"),
        Query.field("title", 'a "quoted" word'),
        Query.field("title", "back\\slash"),
        Query.field("volume", "9", ">="),
        Query.field("volume", ">=9"),
        And((Query.term("smith"), Query.field("year", "2020", ">="))),
    ]

    for query in queries:
        assert parse(str(query)) == query, str(query)


def test_an_empty_text_and_an_empty_query_are_the_same_query(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add({"title": "One"}, key="one")
    manager.add({"title": "Two"}, key="two")

    assert Query.from_text("") == MatchAll()
    assert keys(manager.find("")) == ["one", "two"]
    assert manager.find("") == manager.find(MatchAll())


#: The characters a generated query's text is drawn from: the letters a word uses, and every
#: character the grammar itself gives a meaning to.
_ALPHABET = 'abc01Müller andor-:()"\\^~<>= \t\n'


def generated_text(rng: random.Random, *, as_term: bool) -> str:
    """Draw a piece of query-looking text that a query may hold.

    Parameters
    ----------
    rng : random.Random
        The seeded source of the choices.
    as_term : bool
        Whether the text has to survive the fold, as a term's text must, rather than only
        strip to something a field can compare.

    Returns
    -------
    str
        Text built from the characters the grammar gives a meaning to.
    """
    while True:
        text = "".join(rng.choice(_ALPHABET) for _ in range(rng.randint(1, 6)))
        kept = fold(text) if as_term else text.strip()
        if kept:
            return text


def generated_leaf(rng: random.Random) -> Query:
    """Build a random term or field query, the way a program would build it.

    Parameters
    ----------
    rng : random.Random
        The seeded source of the choices.

    Returns
    -------
    Query
        A :class:`Term` or a :class:`Field`.
    """
    if rng.random() < 0.5:
        return Query.term(generated_text(rng, as_term=True))
    spec = FIELDS[sorted(FIELDS)[rng.randrange(len(FIELDS))]]
    operators = sorted(spec.operators)
    operator = operators[rng.randrange(len(operators))]
    return Query.field(spec.name, generated_text(rng, as_term=False), operator)


def generated_query(rng: random.Random, depth: int) -> Query:
    """Build a random query tree from leaves, connectives and negations.

    Parameters
    ----------
    rng : random.Random
        The seeded source of the choices.
    depth : int
        How many connectives may still be nested below this one.

    Returns
    -------
    Query
        The generated query.
    """
    if depth == 0 or rng.random() < 0.4:
        return generated_leaf(rng)
    if rng.random() < 0.2:
        return ~generated_query(rng, depth - 1)
    children = tuple(generated_query(rng, depth - 1) for _ in range(rng.randint(2, 3)))
    return And(children) if rng.random() < 0.5 else Or(children)


def test_a_generated_query_survives_being_printed_and_read() -> None:
    rng = random.Random(20251210)

    for _ in range(300):
        query = generated_query(rng, 2)
        printed = str(query)

        assert parse(printed) == query, printed
        assert parse(str(parse(printed))) == parse(printed), printed
