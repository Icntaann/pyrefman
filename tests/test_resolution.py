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
