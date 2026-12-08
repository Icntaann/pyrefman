"""An identifier alone is enough to create a reference — when a resolver can answer."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from support import stub_kind

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry
from pyrefman.ports import Resolver

FIELDS = {
    "DOI": "10.1234/widgets",
    "title": "On Widgets",
    "author": [{"family": "Smith", "given": "Jane"}],
    "issued": {"date-parts": [[2020]]},
}


@dataclass
class FakeResolver:
    name: str = "doi"
    schemes: tuple[str, ...] = ("doi",)
    fields: dict[str, Any] | None = None
    error: str | None = None
    seen: list[str] | None = None
    raises: Exception | None = None

    def resolve(self, identifier: str) -> tuple[dict[str, Any] | None, str | None]:
        if self.seen is not None:
            self.seen.append(identifier)
        if self.raises is not None:
            raise self.raises
        return (self.fields, None) if self.error is None else (None, self.error)


@dataclass
class RankedResolver:
    """Answers one scheme and remembers the value it was handed."""

    name: str = "ranked"
    schemes: tuple[str, ...] = ("doi",)
    priority: int = 0
    seen: list[str] | None = None

    def resolve(self, identifier: str) -> tuple[dict[str, Any] | None, str | None]:
        if self.seen is not None:
            self.seen.append(identifier)
        return {"title": self.name}, None


@dataclass
class UnrankedResolver:
    """A resolver from before the port named a priority."""

    name: str = "plain"
    schemes: tuple[str, ...] = ("doi",)
    seen: list[str] | None = None

    def resolve(self, identifier: str) -> tuple[dict[str, Any] | None, str | None]:
        if self.seen is not None:
            self.seen.append(identifier)
        return {"title": self.name}, None


def manager_with(tmp_path: Path, resolver: FakeResolver) -> ReferenceManager:
    registry = Registry()
    registry.register("identifiers", stub_kind(resolver.schemes[0]))
    registry.register("resolvers", resolver)
    return ReferenceManager(tmp_path / "library", registry=registry)


def test_an_identifier_is_resolved_into_a_reference(tmp_path: Path) -> None:
    manager = manager_with(tmp_path, FakeResolver(fields=FIELDS))

    reference = manager.add(identifier="10.1234/widgets", type="article-journal")

    assert reference is not None
    assert reference.title == "On Widgets"
    assert reference.fields["DOI"] == "10.1234/widgets"


def test_the_resolver_name_becomes_the_source(tmp_path: Path) -> None:
    manager = manager_with(tmp_path, FakeResolver(name="crossref", fields=FIELDS))

    reference = manager.add(identifier="10.1234/widgets", type="article-journal")

    assert reference is not None
    assert reference.provenance["title"]["source"] == "crossref"


def test_a_resolved_value_outranks_bibtex_whatever_the_resolver_is_called(tmp_path: Path) -> None:
    manager = manager_with(tmp_path, FakeResolver(name="crossref", fields=FIELDS))
    manager.add(identifier="10.1234/widgets", type="article-journal")

    manager.add(
        {"DOI": "10.1234/widgets", "title": "On Widgets (from a .bib)"},
        type="article-journal",
        source="bibtex",
    )

    assert manager.find("widgets")[0].title == "On Widgets", "an identifier outranks BibTeX"


def test_a_resolved_type_is_used(tmp_path: Path) -> None:
    manager = manager_with(tmp_path, FakeResolver(fields=FIELDS | {"type": "book"}))

    reference = manager.add(identifier="10.1234/widgets", type="article-journal")

    assert reference is not None
    assert reference.type == "book"


def test_a_prefixed_identifier_is_accepted(tmp_path: Path) -> None:
    resolver = FakeResolver(fields=FIELDS, seen=[])
    manager = manager_with(tmp_path, resolver)

    manager.add(identifier="doi:10.1234/widgets", type="article-journal")

    assert resolver.seen == ["10.1234/widgets"], "the prefix is not part of the identifier"


def test_an_arxiv_identifier_reaches_an_arxiv_resolver(tmp_path: Path) -> None:
    resolver = FakeResolver(name="arxiv", schemes=("arxiv",), fields={"title": "Preprint"})
    manager = manager_with(tmp_path, resolver)

    reference = manager.add(identifier="arXiv:2101.00001", type="article-journal")

    assert reference is not None
    assert reference.title == "Preprint"


def test_an_unresolvable_identifier_is_reported_not_raised(tmp_path: Path) -> None:
    manager = manager_with(tmp_path, FakeResolver(error="DOI not found"))

    reference = manager.add(identifier="10.9999/missing", type="article-journal")

    assert reference is None
    assert manager.last_resolution is not None
    assert manager.last_resolution.error == "DOI not found"
    assert manager.find("widgets") == []


def test_a_resolver_that_raises_does_not_take_the_call_down(tmp_path: Path) -> None:
    manager = manager_with(tmp_path, FakeResolver(raises=RuntimeError("network down")))

    reference = manager.add(identifier="10.1234/widgets")

    assert reference is None
    assert manager.last_resolution is not None
    assert "network down" in (manager.last_resolution.error or "")


def test_a_scheme_nobody_claims_is_reported(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("identifiers", stub_kind("doi"))
    registry.register("identifiers", stub_kind("isbn"))
    registry.register("resolvers", FakeResolver(fields=FIELDS))
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    reference = manager.add(identifier="isbn:978-3-16-148410-0", type="book")

    assert reference is None
    assert manager.last_resolution is not None
    assert "isbn" in (manager.last_resolution.error or "")


def test_adding_the_same_identifier_twice_folds(tmp_path: Path) -> None:
    manager = manager_with(tmp_path, FakeResolver(fields=FIELDS))
    first = manager.add(identifier="10.1234/widgets", type="article-journal")
    second = manager.add(identifier="10.1234/widgets", type="article-journal")

    assert first is not None and second is not None
    assert second.id == first.id
    assert len(manager.find("widgets")) == 1


def test_a_resolved_field_loses_against_a_manual_edit(tmp_path: Path) -> None:
    manager = manager_with(tmp_path, FakeResolver(fields=FIELDS))
    manager.add(identifier="10.1234/widgets", type="article-journal")

    manager.add({"DOI": "10.1234/widgets", "title": "On Widgets (corrected)"}, source="manual")

    assert manager.find("widgets")[0].title == "On Widgets (corrected)"


def test_the_fake_resolver_satisfies_the_protocol() -> None:
    resolver = FakeResolver(fields=FIELDS)

    assert isinstance(resolver, Resolver)
    fields, error = resolver.resolve("10.1234/widgets")
    assert isinstance(fields, dict) and error is None


def test_the_lowest_priority_resolver_answers_first(tmp_path: Path) -> None:
    rich = RankedResolver(name="rich", priority=10, seen=[])
    generic = RankedResolver(name="generic", priority=1, seen=[])
    registry = Registry()
    registry.register("identifiers", stub_kind("doi"))
    registry.register("resolvers", rich)
    registry.register("resolvers", generic)
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    reference = manager.add(identifier="10.1234/widgets")

    assert reference is not None
    assert generic.seen == ["10.1234/widgets"]
    assert rich.seen == []
    assert reference.provenance["title"]["source"] == "generic"


def test_equal_priorities_keep_registration_order(tmp_path: Path) -> None:
    first = RankedResolver(name="first", priority=5, seen=[])
    second = RankedResolver(name="second", priority=5, seen=[])
    registry = Registry()
    registry.register("identifiers", stub_kind("doi"))
    registry.register("resolvers", first)
    registry.register("resolvers", second)
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    reference = manager.add(identifier="10.1234/widgets")

    assert reference is not None
    assert first.seen == ["10.1234/widgets"]
    assert second.seen == []
    assert reference.provenance["title"]["source"] == "first"


def test_a_resolver_without_priority_ranks_as_zero(tmp_path: Path) -> None:
    ranked = RankedResolver(name="ranked", priority=1, seen=[])
    plain = UnrankedResolver(seen=[])
    registry = Registry()
    registry.register("identifiers", stub_kind("doi"))
    registry.register("resolvers", ranked)
    registry.register("resolvers", plain)
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    reference = manager.add(identifier="10.1234/widgets")

    assert reference is not None
    assert plain.seen == ["10.1234/widgets"]
    assert ranked.seen == []


def test_an_identifier_without_any_resolver_is_reported(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("identifiers", stub_kind("doi"))
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    reference = manager.add(identifier="10.1234/widgets")

    assert reference is None
    assert manager.last_resolution is not None
    assert "no resolver" in (manager.last_resolution.error or "")
