"""An ISBN reaches a resolver in one canonical form, or it does not reach it at all."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from pyrefman_isbn import isbn_kind

from pyrefman import ReferenceManager
from pyrefman.core.resolution import Identifier
from pyrefman.plugins import Registry


class RecordingResolver:
    """Answers the ISBN scheme and remembers the value it was handed."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.schemes = ("isbn",)
        self.seen: list[str] = []

    def resolve(self, identifier: str) -> tuple[dict[str, Any] | None, str | None]:
        self.seen.append(identifier)
        return {"title": f"Book {identifier}"}, None


def registry_with_kind() -> Registry:
    registry = Registry()
    registry.register("identifiers", isbn_kind())
    return registry


@pytest.mark.parametrize(
    ("text", "canonical"),
    [
        ("isbn:9780262033848", "9780262033848"),
        ("ISBN:978-0-262-03384-8", "9780262033848"),
        ("Isbn:0-262-03384-4", "9780262033848"),
        ("9780262033848", "9780262033848"),
        ("978 0 262 03384 8", "9780262033848"),
        ("0-262-03384-4", "9780262033848"),
        ("020161622X", "9780201616224"),
        ("9791234567896", "9791234567896"),
    ],
)
def test_an_accepted_spelling_becomes_thirteen_digits(text: str, canonical: str) -> None:
    registry = registry_with_kind()

    assert Identifier.parse(text, registry=registry) == Identifier(scheme="isbn", value=canonical)


@pytest.mark.parametrize(
    "text",
    [
        "9780262033849",
        "0-262-03384-5",
        "0201616220",
        "9770262033848",
        "978026203384",
    ],
)
def test_a_bad_check_digit_or_prefix_is_not_an_isbn(text: str) -> None:
    assert Identifier.parse(text, registry=registry_with_kind()) is None


def test_an_isbn_10_reaches_the_resolver_as_thirteen_digits(tmp_path: Path) -> None:
    registry = registry_with_kind()
    resolver = RecordingResolver("isbn-openl")
    registry.register("resolvers", resolver)
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    manager.add(identifier="ISBN:0-262-03384-4")

    assert resolver.seen == ["9780262033848"]


def test_a_bare_isbn_reaches_the_resolver_without_a_prefix(tmp_path: Path) -> None:
    registry = registry_with_kind()
    resolver = RecordingResolver("isbn-openl")
    registry.register("resolvers", resolver)
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    manager.add(identifier="978 0 262 03384 8")

    assert resolver.seen == ["9780262033848"]


def test_a_bad_check_digit_never_reaches_the_resolver(tmp_path: Path) -> None:
    registry = registry_with_kind()
    resolver = RecordingResolver("isbn-openl")
    registry.register("resolvers", resolver)
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    reference = manager.add(identifier="isbn:9780262033849")

    assert reference is None
    assert resolver.seen == []
    assert manager.last_resolution is not None
    assert "invalid isbn" in (manager.last_resolution.error or "")


def test_the_installed_entry_points_register_the_kind_and_open_library() -> None:
    registry = Registry().discover()

    assert "isbn" in registry.identifiers
    assert registry.of("resolvers")["isbn-openl"].name == "isbn-openl"
