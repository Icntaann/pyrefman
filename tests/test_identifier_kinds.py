"""A plugin owns what an identifier of its scheme looks like."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from support import FakeEntryPoint

from pyrefman import ReferenceManager
from pyrefman.core.resolution import Identifier, IdentifierKind, find_identifiers
from pyrefman.plugins import Registry

#: A DOI as ``pyrefman-doi`` knows it, with the prefix left for the validator.
DOI_PATTERN = re.compile(r"(?:doi:)?10\.\d{4,9}/\S+", re.IGNORECASE)

#: A new-style arXiv id.
ARXIV_PATTERN = re.compile(r"arXiv:\d{4}\.\d{4,5}", re.IGNORECASE)


def doi_kind() -> IdentifierKind:
    return IdentifierKind(
        scheme="doi",
        patterns=(DOI_PATTERN,),
        validate=lambda candidate: candidate.split(":", 1)[-1].rstrip("."),
    )


def arxiv_kind() -> IdentifierKind:
    return IdentifierKind(
        scheme="arxiv",
        patterns=(ARXIV_PATTERN,),
        validate=lambda candidate: candidate.split(":", 1)[-1],
    )


def test_parse_returns_the_scheme_and_canonical_form_for_a_registered_kind() -> None:
    registry = Registry()
    registry.register("identifiers", doi_kind())

    parsed = Identifier.parse("doi:10.1234/Widgets", registry=registry)

    assert parsed == Identifier(scheme="doi", value="10.1234/Widgets")


def test_parse_returns_nothing_for_an_unregistered_kind() -> None:
    assert Identifier.parse("doi:10.1234/Widgets", registry=Registry()) is None


def test_a_validator_that_refuses_the_candidate_does_not_claim_it() -> None:
    registry = Registry()
    registry.register(
        "identifiers",
        IdentifierKind(
            scheme="doi",
            patterns=(DOI_PATTERN,),
            validate=lambda candidate: None,
        ),
    )

    assert Identifier.parse("doi:10.1234/Widgets", registry=registry) is None


def test_a_broken_validator_does_not_hide_a_later_kind() -> None:
    def reject(candidate: str) -> str | None:
        raise ValueError("bad check digit")

    registry = Registry()
    registry.register(
        "identifiers",
        IdentifierKind(scheme="broken", patterns=(DOI_PATTERN,), validate=reject),
    )
    registry.register("identifiers", doi_kind())

    parsed = Identifier.parse("doi:10.1234/Widgets", registry=registry)

    assert parsed == Identifier(scheme="doi", value="10.1234/Widgets")


def test_find_identifiers_returns_every_match_in_text_order() -> None:
    registry = Registry()
    registry.register("identifiers", doi_kind())
    registry.register("identifiers", arxiv_kind())
    text = "The preprint arXiv:2101.00001 cites doi:10.1234/Widgets."

    found = find_identifiers(text, registry=registry)

    assert found == [
        Identifier(scheme="arxiv", value="2101.00001"),
        Identifier(scheme="doi", value="10.1234/Widgets"),
    ]


def test_a_second_kind_for_one_scheme_is_refused_and_reported() -> None:
    registry = Registry()
    first = doi_kind()
    second = IdentifierKind(
        scheme="doi",
        patterns=(re.compile(r"10\.\d{4,9}/\S+"),),
        validate=lambda candidate: None,
    )

    registry.register("identifiers", first)
    registry.register("identifiers", second)

    assert registry.identifiers == {"doi": first}
    assert any("doi" in warning and "already" in warning for warning in registry.warnings)


def test_discovery_reports_a_kind_that_fails_to_load() -> None:
    entries = [
        FakeEntryPoint("broken", error=ImportError("missing dependency")),
        FakeEntryPoint("doi", factory=doi_kind),
    ]

    registry = Registry().discover(
        loader=lambda group: entries if group == "pyrefman.identifiers" else []
    )

    assert list(registry.identifiers) == ["doi"]
    assert any(
        "broken" in warning and "missing dependency" in warning for warning in registry.warnings
    )


def test_discovery_refuses_a_second_owner_of_a_scheme() -> None:
    entries = [
        FakeEntryPoint("first", factory=doi_kind),
        FakeEntryPoint("second", factory=doi_kind),
    ]

    registry = Registry().discover(
        loader=lambda group: entries if group == "pyrefman.identifiers" else []
    )

    assert list(registry.identifiers) == ["doi"]
    assert any("already owned" in warning for warning in registry.warnings)


def test_an_unknown_identifier_error_names_the_installed_kinds(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("identifiers", doi_kind())
    registry.register("identifiers", arxiv_kind())
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    reference = manager.add(identifier="pmid:12345")

    assert reference is None
    assert manager.last_resolution is not None
    error = manager.last_resolution.error or ""
    assert "pmid" in error
    assert "doi" in error and "arxiv" in error


class RecordingResolver:
    """Answers one scheme and remembers the value it was handed."""

    def __init__(self, name: str, schemes: tuple[str, ...]) -> None:
        self.name = name
        self.schemes = schemes
        self.seen: list[str] = []

    def resolve(self, identifier: str) -> tuple[dict[str, Any] | None, str | None]:
        self.seen.append(identifier)
        return {"title": f"Work {identifier}"}, None


def test_a_value_no_installed_kind_owns_is_unknown(tmp_path: Path) -> None:
    registry = Registry()
    resolver = RecordingResolver("doi", ("doi",))
    registry.register("resolvers", resolver)
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    reference = manager.add(identifier="10.1234/Widgets")

    assert reference is None, "recognising a DOI without a DOI kind is the core's old job"
    assert resolver.seen == []
    assert manager.last_resolution is not None
    assert manager.last_resolution.error == (
        "unknown identifier '10.1234/Widgets': this installation provides no identifier scheme"
    )


def test_only_the_scheme_a_registered_kind_owns_is_recognised(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("identifiers", arxiv_kind())
    resolver = RecordingResolver("doi", ("doi",))
    registry.register("resolvers", resolver)
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    reference = manager.add(identifier="10.1234/Widgets")

    assert reference is None
    assert resolver.seen == []
    assert manager.last_resolution is not None
    assert manager.last_resolution.error == (
        "unknown identifier '10.1234/Widgets': this installation provides the schemes arxiv"
    )


def test_a_prefix_for_a_scheme_nobody_owns_is_unknown(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("identifiers", arxiv_kind())
    resolver = RecordingResolver("doi", ("doi",))
    registry.register("resolvers", resolver)
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    reference = manager.add(identifier="doi:10.1234/Widgets")

    assert reference is None, "a prefix does not install the kind that owns it"
    assert resolver.seen == []
    assert manager.last_resolution is not None
    assert manager.last_resolution.error == (
        "unknown identifier 'doi:10.1234/Widgets': this installation provides the schemes arxiv"
    )


def test_a_resolver_receives_the_canonical_form_of_a_registered_kind(
    tmp_path: Path,
) -> None:
    registry = Registry()
    registry.register(
        "identifiers",
        IdentifierKind(
            scheme="widget",
            patterns=(re.compile(r"widget:[a-z]-\d+", re.IGNORECASE),),
            validate=lambda candidate: candidate.split(":", 1)[1].upper(),
        ),
    )
    resolver = RecordingResolver("widgets", ("widget",))
    registry.register("resolvers", resolver)
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    reference = manager.add(identifier="widget:a-7")

    assert reference is not None
    assert resolver.seen == ["A-7"]
    assert reference.title == "Work A-7"


def test_a_value_a_registered_kind_refuses_never_reaches_a_resolver(tmp_path: Path) -> None:
    registry = Registry()
    registry.register(
        "identifiers",
        IdentifierKind(
            scheme="doi",
            patterns=(re.compile(r"doi:\S+", re.IGNORECASE),),
            validate=lambda candidate: None,
        ),
    )
    resolver = RecordingResolver("doi", ("doi",))
    registry.register("resolvers", resolver)
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    reference = manager.add(identifier="doi:10.1234/Widgets")

    assert reference is None
    assert resolver.seen == []
    assert manager.last_resolution is not None
    assert "invalid doi" in (manager.last_resolution.error or "")
