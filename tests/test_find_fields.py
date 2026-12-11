"""A field query names one field, and each kind of value compares by its own rule.

The subject is ``ReferenceManager.find`` with ``field:value`` text: a text field, a name
list, a date, a number, a page, a collection and an attachment, plus the register that
decides which field names exist. Every case runs through the façade against a temporary
library and asserts on the values it returns.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pyrefman import Query, QuerySyntaxError, ReferenceManager
from pyrefman.core.fields import FIELDS, FieldSpec
from pyrefman.plugins import Registry

#: The register rows whose value a Reference also carries as an identifier.
IDENTIFIERS = frozenset({"DOI", "ISBN", "arXiv"})


def library(tmp_path: Path) -> ReferenceManager:
    return ReferenceManager(tmp_path / "library", registry=Registry())


def keys(found: list) -> list[str]:
    return [reference.citation_key for reference in found]


def test_a_name_field_finds_the_family_name(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add(
        {"title": "On Widgets", "author": [{"family": "Smith", "given": "Jane"}]},
        type="article-journal",
        key="smith2020",
    )

    assert keys(manager.find("author:smith")) == ["smith2020"]


def test_a_name_field_finds_the_joined_given_and_family_form(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add(
        {"title": "On Widgets", "author": [{"family": "Smith", "given": "Jane"}]},
        type="article-journal",
        key="smith2020",
    )

    assert keys(manager.find("author:jane smith")) == ["smith2020"]
    assert keys(manager.find("author:Smith, Jane")) == ["smith2020"]


def test_a_name_field_finds_an_institutional_author_by_its_literal(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add(
        {"title": "On Widgets", "author": [{"literal": "European Space Agency"}]},
        type="article-journal",
        key="esa-2020",
    )

    assert keys(manager.find("author:European Space Agency")) == ["esa-2020"]


def test_a_field_alias_names_the_field_it_stands_for(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add(
        {"title": "On Widgets", "author": [{"family": "Smith", "given": "Jane"}]},
        type="article-journal",
        key="smith2020",
    )

    assert keys(manager.find("by:smith")) == ["smith2020"]


def test_an_equality_operator_compares_one_name_component(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add(
        {"title": "On Widgets", "author": [{"family": "Smith", "given": "Jane"}]},
        type="article-journal",
        key="smith2020",
    )

    assert keys(manager.find("author:==smith")) == ["smith2020"]
    assert keys(manager.find("author:==smi")) == []
    assert keys(manager.find("author:^smi")) == ["smith2020"]


def test_a_year_matches_a_record_issued_at_a_finer_granularity(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add(
        {"title": "On Widgets", "issued": {"date-parts": [[2020, 3, 4]]}},
        type="article-journal",
        key="smith2020",
    )

    assert keys(manager.find("year:2020")) == ["smith2020"]
    assert keys(manager.find("issued:2020-03")) == ["smith2020"]
    assert keys(manager.find("issued:2019")) == []


def test_a_year_boundary_includes_the_whole_boundary_year(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add(
        {"title": "Older", "issued": {"date-parts": [[1999, 12, 31]]}},
        type="article-journal",
        key="older1999",
    )
    manager.add(
        {"title": "Newer", "issued": {"date-parts": [[2001, 1, 1]]}},
        type="article-journal",
        key="newer2001",
    )

    assert keys(manager.find("year:<=1999")) == ["older1999"]
    assert keys(manager.find("year:>=2000")) == ["newer2001"]


def test_a_number_compares_numerically_before_it_compares_as_text(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add({"title": "Nine", "volume": "9"}, key="nine")
    manager.add({"title": "Ten", "volume": "10"}, key="ten")
    manager.add({"title": "Ninety", "volume": "90"}, key="ninety")

    assert keys(manager.find("volume:9")) == ["nine"]
    assert keys(manager.find("volume:10")) == ["ten"]
    assert keys(manager.find("volume:^9")) == ["nine", "ninety"]
    assert keys(manager.find("volume:>=10")) == ["ninety", "ten"]


def test_a_value_that_is_not_a_number_matches_as_text(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add({"title": "Loose leaves", "volume": "unpaginated"}, key="loose")

    assert keys(manager.find("volume:unpaginated")) == ["loose"]


def test_a_page_is_a_whole_label_and_not_a_substring(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add({"title": "One page", "page": "12"}, key="short-page")
    manager.add({"title": "Longer page", "page": "120"}, key="long-page")

    assert keys(manager.find("page:12")) == ["short-page"]


def test_a_collection_matches_its_tree_but_not_a_longer_name(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add({"title": "Parent"}, key="parent", collections=["Konferenzen"])
    manager.add({"title": "Child"}, key="child", collections=["Konferenzen/2024"])
    manager.add({"title": "Namesake"}, key="namesake", collections=["Konferenzen2"])

    assert keys(manager.find("collection:Konferenzen")) == ["parent", "child"]


def test_an_attachment_is_found_by_its_file_name(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add({"title": "On Widgets"}, key="smith2020")
    origin = tmp_path / "origin.pdf"
    origin.write_bytes(b"%PDF-1.4\n")
    manager.attach("smith2020", origin)

    assert keys(manager.find("attachment:origin.pdf")) == ["smith2020"]


def test_the_model_fields_are_named_like_any_other(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add({"title": "On Widgets"}, type="article-journal", key="smith2020")
    manager.rename("smith2020", "smith-widgets-2020")

    assert keys(manager.find("key:smith2020")) == ["smith-widgets-2020"]
    assert keys(manager.find("type:article-journal")) == ["smith-widgets-2020"]


def term_addressable(spec: FieldSpec) -> bool:
    """Whether a bare word reaches what this register row names.

    A term reaches the title, every key and alias, the names and the identifiers; any
    other field is answered only when a query names it.

    Parameters
    ----------
    spec : FieldSpec
        The register row.

    Returns
    -------
    bool
        ``True`` for the title, the keys, the name lists and the identifier fields.
    """
    return spec.name == "title" or spec.kind in ("key", "name") or spec.name in IDENTIFIERS


def test_every_register_row_is_reachable_by_its_name_and_by_a_bare_word(
    tmp_path: Path,
) -> None:
    manager = library(tmp_path)
    expected: dict[str, tuple[str, str]] = {}
    for index, spec in enumerate(FIELDS.values()):
        token = f"row-{spec.name}-token"
        value = token
        fields: dict[str, object] = {"title": f"Row number {index}"}
        collections: list[str] = []
        item_type = "article"
        attachment: Path | None = None
        key = f"row-{index}"
        if spec.kind == "name":
            fields = fields | {spec.name: [{"family": token}]}
        elif spec.kind == "date":
            year = 1700 + index
            value = str(year)
            fields = fields | {spec.name: {"date-parts": [[year]]}}
        elif spec.kind == "number":
            number = 7000 + index
            value = str(number)
            fields = fields | {spec.name: str(number)}
        elif spec.kind == "key":
            key = token
            value = token
        elif spec.kind == "collection":
            collections = [token]
        elif spec.kind == "type":
            item_type = token
        elif spec.kind == "attachment":
            attachment = tmp_path / f"{token}.pdf"
            attachment.write_bytes(b"%PDF-1.4\n")
            value = attachment.name
        else:
            fields = fields | {spec.name: token}
        manager.add(fields, type=item_type, key=key, collections=collections)
        if attachment is not None:
            manager.attach(key, attachment)
        expected[spec.name] = (key, value)

    for name, (key, value) in expected.items():
        spec = FIELDS[name]
        assert keys(manager.find(f"{name}:{value}")) == [key], name
        if term_addressable(spec):
            assert key in keys(manager.find(value)), f"a bare word reaches {name}"
        else:
            assert keys(manager.find(value)) == [], f"a bare word leaves {name} alone"


def test_a_text_field_compares_its_value_as_folded_text(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add({"title": "On Widgets"}, key="smith2020")
    manager.add({"title": "Unrelated"}, key="other")

    assert keys(manager.find("title:widgets")) == ["smith2020"]
    assert keys(manager.find("TITLE:WIDGETS")) == ["smith2020"]


def test_a_field_name_is_case_insensitive_and_an_alias_resolves(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add(
        {"title": "On Widgets", "DOI": "10.1000/xyz", "container-title": "Journal of Widgets"},
        key="smith2020",
    )

    assert keys(manager.find("doi:10.1000/xyz")) == ["smith2020"]
    assert keys(manager.find("DOI:10.1000/XYZ")) == ["smith2020"]
    assert keys(manager.find("journal:widgets")) == ["smith2020"]


def test_text_that_only_looks_like_a_field_stays_a_term(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add({"title": "Nature: a review"}, key="nature")
    manager.add({"title": "Unrelated", "DOI": "10.1234/x"}, key="doi-record")

    assert keys(manager.find("Nature: a review")) == ["nature"]
    assert keys(manager.find("10.1234/x")) == ["doi-record"]


def test_a_program_can_build_a_field_query_without_text(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add(
        {"title": "On Widgets", "author": [{"family": "Smith", "given": "Jane"}]},
        key="smith2020",
    )

    query = Query.field("author", value="smith")

    assert str(query) == "author:smith"
    assert keys(manager.find(query)) == ["smith2020"]
    assert keys(manager.find(str(query))) == ["smith2020"]


def test_a_field_without_a_value_is_refused() -> None:
    with pytest.raises(ValueError):
        Query.from_text("title:")
    with pytest.raises(ValueError):
        Query.field("volume", value="   ")


def test_an_invalid_regular_expression_is_a_syntax_error_when_the_query_is_built(
    tmp_path: Path,
) -> None:
    manager = library(tmp_path)

    # The library is empty, so nothing would evaluate the pattern: the query has to refuse
    # it when it is built rather than when a record happens to be compared.
    with pytest.raises(QuerySyntaxError):
        manager.find("title:~[")
    with pytest.raises(QuerySyntaxError):
        Query.field("title", "~", "[")
