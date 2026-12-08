"""Choosing a resolver is a pure decision, testable without the façade."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from support import stub_kind

from pyrefman.core.resolution import resolve
from pyrefman.ports import Resolver

KINDS = {"doi": stub_kind("doi")}


@dataclass
class StubResolver:
    """A resolver that answers with exactly what a test handed it."""

    name: str
    schemes: tuple[str, ...] = ("doi",)
    fields: dict[str, Any] | None = None
    error: str | None = None
    raises: Exception | None = None
    priority: int = 0
    seen: list[str] = field(default_factory=list)

    def resolve(self, identifier: str) -> tuple[dict[str, Any] | None, str | None]:
        self.seen.append(identifier)
        if self.raises is not None:
            raise self.raises
        if self.error is not None:
            return None, self.error
        return self.fields, None


def test_the_lowest_priority_resolver_answers_first() -> None:
    general = StubResolver(name="general", priority=9, fields={"title": "General"})
    precise = StubResolver(name="precise", priority=1, fields={"title": "Precise"})

    report = resolve("10.1234/widgets", kinds=KINDS, resolvers=[general, precise])

    assert report.source == "precise"
    assert report.fields == {"title": "Precise"}
    assert precise.seen == ["10.1234/widgets"]
    assert general.seen == []


def test_the_stub_resolver_satisfies_the_port() -> None:
    assert isinstance(StubResolver(name="stub"), Resolver)


@dataclass
class UnrankedResolver:
    """A resolver from before the port named a priority."""

    name: str = "plain"
    schemes: tuple[str, ...] = ("doi",)
    seen: list[str] = field(default_factory=list)

    def resolve(self, identifier: str) -> tuple[dict[str, Any] | None, str | None]:
        self.seen.append(identifier)
        return {"title": "Plain"}, None


@dataclass
class BrokenResolver:
    """A resolver whose answer does not match the port."""

    name: str = "broken"
    schemes: tuple[str, ...] = ("doi",)
    answer: Any = None

    def resolve(self, identifier: str) -> Any:
        return self.answer, None


def test_equal_priorities_keep_the_order_given() -> None:
    first = StubResolver(name="first", priority=5, fields={"title": "First"})
    second = StubResolver(name="second", priority=5, fields={"title": "Second"})

    report = resolve("10.1234/widgets", kinds=KINDS, resolvers=[first, second])

    assert report.source == "first"
    assert report.fields == {"title": "First"}
    assert second.seen == []


def test_a_resolver_without_priority_ranks_as_zero() -> None:
    ranked = StubResolver(name="ranked", priority=1, fields={"title": "Ranked"})
    plain = UnrankedResolver()

    report = resolve("10.1234/widgets", kinds=KINDS, resolvers=[ranked, plain])

    assert report.source == "plain"
    assert ranked.seen == []


def test_a_prefix_is_not_part_of_the_identifier_handed_to_a_resolver() -> None:
    resolver = StubResolver(name="doi", fields={"title": "Widgets"})

    report = resolve("doi:10.1234/widgets", kinds=KINDS, resolvers=[resolver])

    assert report.scheme == "doi"
    assert resolver.seen == ["10.1234/widgets"]


def test_a_resolver_that_raises_is_reported() -> None:
    resolver = StubResolver(name="raiser", raises=RuntimeError("network down"))

    report = resolve("10.1234/widgets", kinds=KINDS, resolvers=[resolver])

    assert report.ok is False
    assert report.error == "raiser raised network down"


def test_a_raising_resolver_falls_through_to_the_next_candidate() -> None:
    raiser = StubResolver(name="raiser", raises=RuntimeError("network down"))
    fallback = StubResolver(name="fallback", priority=1, fields={"title": "Fallback"})

    report = resolve("10.1234/widgets", kinds=KINDS, resolvers=[raiser, fallback])

    assert report.ok is True
    assert report.source == "fallback"
    assert report.fields == {"title": "Fallback"}


def test_a_non_mapping_answer_is_reported() -> None:
    resolver = BrokenResolver(answer="not fields")

    report = resolve("10.1234/widgets", kinds=KINDS, resolvers=[resolver])

    assert report.ok is False
    assert report.error == "broken returned str, not fields"


def test_a_non_mapping_answer_falls_through_to_the_next_candidate() -> None:
    broken = BrokenResolver(answer="not fields")
    fallback = StubResolver(name="fallback", priority=1, fields={"title": "Fallback"})

    report = resolve("10.1234/widgets", kinds=KINDS, resolvers=[broken, fallback])

    assert report.source == "fallback"
    assert report.fields == {"title": "Fallback"}


def test_an_error_string_is_reported() -> None:
    resolver = StubResolver(name="doi", error="DOI not found")

    report = resolve("10.1234/widgets", kinds=KINDS, resolvers=[resolver])

    assert report.ok is False
    assert report.error == "DOI not found"


def test_an_error_string_falls_through_to_the_next_candidate() -> None:
    missing = StubResolver(name="missing", error="DOI not found")
    fallback = StubResolver(name="fallback", priority=1, fields={"title": "Fallback"})

    report = resolve("10.1234/widgets", kinds=KINDS, resolvers=[missing, fallback])

    assert report.source == "fallback"
    assert fallback.seen == ["10.1234/widgets"]


def test_an_empty_answer_falls_through_to_the_next_candidate() -> None:
    empty = StubResolver(name="empty", fields={})
    fallback = StubResolver(name="fallback", priority=1, fields={"title": "Fallback"})

    report = resolve("10.1234/widgets", kinds=KINDS, resolvers=[empty, fallback])

    assert report.source == "fallback"


def test_an_empty_answer_keeps_the_reason_an_earlier_candidate_gave() -> None:
    missing = StubResolver(name="missing", error="DOI not found")
    empty = StubResolver(name="empty", priority=1, fields={})

    report = resolve("10.1234/widgets", kinds=KINDS, resolvers=[missing, empty])

    assert report.ok is False
    assert report.error == "DOI not found"


def test_a_scheme_nobody_claims_is_reported() -> None:
    kinds = {"doi": stub_kind("doi"), "isbn": stub_kind("isbn")}
    resolver = StubResolver(name="doi", fields={"title": "Widgets"})

    report = resolve("isbn:978-3-16-148410-0", kinds=kinds, resolvers=[resolver])

    assert report.scheme == "isbn"
    assert report.ok is False
    assert report.error == "no resolver claims the scheme 'isbn'"


def test_an_identifier_no_kind_recognises_is_reported() -> None:
    report = resolve("not an identifier", kinds=KINDS, resolvers=[])

    assert report.scheme == "unknown"
    assert report.error == (
        "unknown identifier 'not an identifier': this installation provides the schemes doi"
    )


def test_a_prefix_naming_an_uninstalled_scheme_is_reported_as_unknown() -> None:
    report = resolve("isbn:978-3-16-148410-0", kinds=KINDS, resolvers=[])

    assert report.scheme == "isbn"
    assert report.error == (
        "unknown identifier 'isbn:978-3-16-148410-0': this installation provides the schemes doi"
    )


def test_a_prefix_naming_an_installed_kind_is_reported_as_invalid() -> None:
    report = resolve("doi:not-a-doi", kinds=KINDS, resolvers=[])

    assert report.scheme == "doi"
    assert report.error == "invalid doi identifier 'doi:not-a-doi'"


def test_a_custom_payload_becomes_our_own_block() -> None:
    resolver = StubResolver(
        name="arxiv",
        fields={"title": "Preprint", "custom": {"identifiers": {"arXiv": "2101.00001"}}},
    )

    report = resolve("10.1234/widgets", kinds=KINDS, resolvers=[resolver])

    assert report.custom == {"identifiers": {"arXiv": "2101.00001"}}
    assert "custom" not in report.fields


def test_a_model_owned_custom_key_is_ignored_and_named() -> None:
    resolver = StubResolver(
        name="arxiv",
        fields={
            "title": "Preprint",
            "custom": {"aliases": ["stolen"], "identifiers": {"arXiv": "2101.00001"}},
        },
    )

    report = resolve("10.1234/widgets", kinds=KINDS, resolvers=[resolver])

    assert report.custom == {"identifiers": {"arXiv": "2101.00001"}}
    assert report.notes == ("arxiv: aliases belong to the model and were ignored",)


def test_reserved_fields_are_dropped_and_named_but_type_survives() -> None:
    resolver = StubResolver(
        name="stub",
        fields={"title": "Preprint", "id": "forged", "citation-key": "forged", "type": "book"},
    )

    report = resolve("10.1234/widgets", kinds=KINDS, resolvers=[resolver])

    assert report.fields == {"title": "Preprint", "type": "book"}
    assert report.notes == ("stub: citation-key, id is set by the library and was ignored",)


def test_model_owned_fields_are_dropped_and_named() -> None:
    resolver = StubResolver(
        name="stub",
        fields={"title": "Preprint", "aliases": ["stolen"], "provenance": {}},
    )

    report = resolve("10.1234/widgets", kinds=KINDS, resolvers=[resolver])

    assert report.fields == {"title": "Preprint"}
    assert report.notes == ("stub: aliases, provenance is set by the library and was ignored",)


def test_the_report_says_what_was_read_and_who_answered() -> None:
    resolver = StubResolver(name="crossref", fields={"title": "Widgets"})

    report = resolve("10.1234/widgets", kinds=KINDS, resolvers=[resolver])

    assert report.identifier == "10.1234/widgets"
    assert report.scheme == "doi"
    assert report.source == "crossref"
    assert report.ok is True
