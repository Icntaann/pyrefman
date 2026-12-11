"""The field register as a frozen contract.

The register decides which names a query may use, what kind each value is and which
operators it admits. That is a promise to anyone who writes a query, so it is written down
here as literals: a row the code stops consulting fails the row walk in
``test_find_fields``, and a row whose meaning changed fails here.
"""

from __future__ import annotations

from pyrefman.core.fields import (
    FIELDS,
    NARROWABLE_KINDS,
    UNNARROWABLE_KINDS,
    field_spec,
    narrowing_needle,
)

TEXT = frozenset({"", "==", "^", "~"})
NUMBER = frozenset({"", "==", "^", "~", ">", ">=", "<", "<="})
DATE = frozenset({"", "==", ">", ">=", "<", "<="})

#: Each canonical name, and what the register says about it: kind, admitted operators,
#: aliases and the operator a bare value is compared with.
REGISTER: dict[str, tuple[str, frozenset[str], tuple[str, ...], str]] = {
    "title": ("text", TEXT, (), ""),
    "container-title": ("text", TEXT, ("journal",), ""),
    "collection-title": ("text", TEXT, (), ""),
    "container-title-short": ("text", TEXT, (), ""),
    "original-title": ("text", TEXT, (), ""),
    "part-title": ("text", TEXT, (), ""),
    "reviewed-title": ("text", TEXT, (), ""),
    "title-short": ("text", TEXT, (), ""),
    "volume-title": ("text", TEXT, (), ""),
    "abstract": ("text", TEXT, (), ""),
    "annote": ("text", TEXT, (), ""),
    "archive": ("text", TEXT, (), ""),
    "archive-place": ("text", TEXT, (), ""),
    "archive_collection": ("text", TEXT, (), ""),
    "archive_location": ("text", TEXT, (), ""),
    "authority": ("text", TEXT, (), ""),
    "call-number": ("text", TEXT, (), ""),
    "citation-label": ("text", TEXT, (), ""),
    "dimensions": ("text", TEXT, (), ""),
    "division": ("text", TEXT, (), ""),
    "DOI": ("text", TEXT, (), ""),
    "event": ("text", TEXT, (), ""),
    "event-place": ("text", TEXT, (), ""),
    "event-title": ("text", TEXT, (), ""),
    "genre": ("text", TEXT, (), ""),
    "ISBN": ("text", TEXT, (), ""),
    "ISSN": ("text", TEXT, (), ""),
    "jurisdiction": ("text", TEXT, (), ""),
    "keyword": ("text", TEXT, (), ""),
    "language": ("text", TEXT, (), ""),
    "license": ("text", TEXT, (), ""),
    "medium": ("text", TEXT, (), ""),
    "note": ("text", TEXT, (), ""),
    "original-publisher": ("text", TEXT, (), ""),
    "original-publisher-place": ("text", TEXT, (), ""),
    "PMCID": ("text", TEXT, (), ""),
    "PMID": ("text", TEXT, (), ""),
    "publisher": ("text", TEXT, (), ""),
    "publisher-place": ("text", TEXT, (), ""),
    "references": ("text", TEXT, (), ""),
    "reviewed-genre": ("text", TEXT, (), ""),
    "scale": ("text", TEXT, (), ""),
    "source": ("text", TEXT, (), ""),
    "status": ("text", TEXT, (), ""),
    "URL": ("text", TEXT, (), ""),
    "year-suffix": ("text", TEXT, (), ""),
    "arXiv": ("text", TEXT, (), ""),
    "chapter-number": ("text", TEXT, (), ""),
    "citation-number": ("text", TEXT, (), ""),
    "collection-number": ("text", TEXT, (), ""),
    "edition": ("text", TEXT, (), ""),
    "first-reference-note-number": ("text", TEXT, (), ""),
    "locator": ("text", TEXT, (), ""),
    "number": ("text", TEXT, (), ""),
    "number-of-volumes": ("text", TEXT, (), ""),
    "page-first": ("text", TEXT, (), ""),
    "part-number": ("text", TEXT, (), ""),
    "printing-number": ("text", TEXT, (), ""),
    "section": ("text", TEXT, (), ""),
    "supplement-number": ("text", TEXT, (), ""),
    "page": ("text", TEXT, (), "=="),
    "volume": ("number", NUMBER, (), ""),
    "issue": ("number", NUMBER, (), ""),
    "number-of-pages": ("number", NUMBER, (), ""),
    "author": ("name", TEXT, ("by",), ""),
    "chair": ("name", TEXT, (), ""),
    "collection-editor": ("name", TEXT, (), ""),
    "compiler": ("name", TEXT, (), ""),
    "composer": ("name", TEXT, (), ""),
    "container-author": ("name", TEXT, (), ""),
    "contributor": ("name", TEXT, (), ""),
    "curator": ("name", TEXT, (), ""),
    "director": ("name", TEXT, (), ""),
    "editor": ("name", TEXT, (), ""),
    "editor-translator": ("name", TEXT, (), ""),
    "editorial-director": ("name", TEXT, (), ""),
    "executive-producer": ("name", TEXT, (), ""),
    "guest": ("name", TEXT, (), ""),
    "host": ("name", TEXT, (), ""),
    "illustrator": ("name", TEXT, (), ""),
    "interviewer": ("name", TEXT, (), ""),
    "narrator": ("name", TEXT, (), ""),
    "organizer": ("name", TEXT, (), ""),
    "original-author": ("name", TEXT, (), ""),
    "performer": ("name", TEXT, (), ""),
    "producer": ("name", TEXT, (), ""),
    "recipient": ("name", TEXT, (), ""),
    "reviewed-author": ("name", TEXT, (), ""),
    "script-writer": ("name", TEXT, (), ""),
    "series-creator": ("name", TEXT, (), ""),
    "translator": ("name", TEXT, (), ""),
    "issued": ("date", DATE, ("year",), ""),
    "accessed": ("date", DATE, (), ""),
    "available-date": ("date", DATE, (), ""),
    "event-date": ("date", DATE, (), ""),
    "original-date": ("date", DATE, (), ""),
    "submitted": ("date", DATE, (), ""),
    "key": ("key", TEXT, ("citation-key",), ""),
    "collection": ("collection", TEXT, (), ""),
    "type": ("type", TEXT, (), ""),
    "attachment": ("attachment", TEXT, (), ""),
}


def test_every_register_row_is_the_frozen_one() -> None:
    actual = {
        spec.name: (spec.kind, spec.operators, spec.aliases, spec.default_operator)
        for spec in FIELDS.values()
    }

    assert actual == REGISTER


def test_every_registered_alias_resolves_to_its_field() -> None:
    for name, (_, _, aliases, _) in REGISTER.items():
        for alias in aliases:
            spec = field_spec(alias)

            assert spec is not None, alias
            assert spec.name == name, alias


def test_a_name_that_is_not_in_the_register_is_not_a_field() -> None:
    assert field_spec("nature") is None
    assert field_spec("10.1234/x") is None


def test_every_register_kind_says_whether_the_search_text_can_narrow_it() -> None:
    kinds = {spec.kind for spec in FIELDS.values()}

    assert kinds == NARROWABLE_KINDS | UNNARROWABLE_KINDS
    assert not NARROWABLE_KINDS & UNNARROWABLE_KINDS


def test_a_narrowing_needle_is_the_folded_value_the_search_text_holds() -> None:
    assert narrowing_needle(field_spec("author"), "", "Müller") == "muller"
    assert narrowing_needle(field_spec("collection"), "", "Konferenzen/") == "konferenzen"
    assert narrowing_needle(field_spec("title"), "^", "Widgets") == "widgets"
    assert narrowing_needle(field_spec("title"), "~", "widgets") is None
    assert narrowing_needle(field_spec("year"), "", "2020") is None
    assert narrowing_needle(field_spec("volume"), ">=", "9") is None
