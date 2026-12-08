"""A resolver can hand the record data CSL has no field for — without forging the rest."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from support import stub_kind

from pyrefman import ReferenceManager
from pyrefman.adapters import RECORD_NAME
from pyrefman.plugins import Registry

FIELDS = {
    "title": "Widgets Preprint",
    "author": [{"family": "Smith", "given": "Jane"}],
    "issued": {"date-parts": [[2021]]},
}


@dataclass
class FakeResolver:
    name: str = "arxiv"
    schemes: tuple[str, ...] = ("arxiv",)
    fields: dict[str, Any] | None = None

    def resolve(self, identifier: str) -> tuple[dict[str, Any] | None, str | None]:
        return dict(self.fields or FIELDS), None


def manager_with(tmp_path: Path, fields: dict[str, Any]) -> ReferenceManager:
    registry = Registry()
    registry.register("identifiers", stub_kind("arxiv"))
    registry.register("resolvers", FakeResolver(fields=fields))
    return ReferenceManager(tmp_path / "library", registry=registry)


def test_a_resolver_can_store_an_identifier_csl_has_no_field_for(tmp_path: Path) -> None:
    manager = manager_with(tmp_path, FIELDS | {"custom": {"identifiers": {"arXiv": "2101.00001"}}})

    reference = manager.add(identifier="arXiv:2101.00001", type="article-journal")

    assert reference is not None
    assert reference.refman_extra == {"identifiers": {"arXiv": "2101.00001"}}


def test_that_identifier_survives_a_round_trip(tmp_path: Path) -> None:
    manager = manager_with(tmp_path, FIELDS | {"custom": {"identifiers": {"arXiv": "2101.00001"}}})
    manager.add(identifier="arXiv:2101.00001", type="article-journal")

    record = yaml.safe_load(next(tmp_path.rglob(RECORD_NAME)).read_text(encoding="utf-8"))
    reopened = ReferenceManager(tmp_path).find("preprint")[0]

    assert record["custom"]["refman"]["identifiers"] == {"arXiv": "2101.00001"}
    assert reopened.identifiers() == [("arxiv", "2101.00001")]


def test_a_stored_identifier_makes_duplicates_recognisable(tmp_path: Path) -> None:
    manager = manager_with(tmp_path, FIELDS | {"custom": {"identifiers": {"arXiv": "2101.00001"}}})
    first = manager.add(identifier="arXiv:2101.00001", type="article-journal")
    second = manager.add(identifier="arXiv:2101.00001", type="article-journal")

    assert first is not None and second is not None
    assert second.id == first.id


def test_a_resolver_cannot_write_the_models_own_bookkeeping(tmp_path: Path) -> None:
    manager = manager_with(
        tmp_path,
        FIELDS
        | {
            "custom": {
                "aliases": ["stolen"],
                "attachments": [{"path": "/etc/passwd"}],
                "identifiers": {"arXiv": "2101.00001"},
            }
        },
    )

    reference = manager.add(identifier="arXiv:2101.00001", type="article-journal")

    assert reference is not None
    assert reference.aliases == []
    assert reference.attachments == []
    assert reference.refman_extra == {"identifiers": {"arXiv": "2101.00001"}}


def test_a_resolver_is_told_what_was_ignored(tmp_path: Path) -> None:
    manager = manager_with(
        tmp_path,
        FIELDS | {"id": "forged", "citation-key": "forged", "custom": {"aliases": ["x"]}},
    )

    manager.add(identifier="arXiv:2101.00001", type="article-journal")

    notes = " ".join(manager.last_resolution.notes)
    assert "aliases" in notes
    assert "citation-key" in notes
    assert "id" in notes


def test_a_type_from_the_resolver_still_wins(tmp_path: Path) -> None:
    manager = manager_with(tmp_path, FIELDS | {"type": "posted-content"})

    reference = manager.add(identifier="arXiv:2101.00001", type="article-journal")

    assert reference is not None
    assert reference.type == "posted-content"


def test_a_folded_in_identifier_survives_a_merge(tmp_path: Path) -> None:
    preprint = {"title": "Widgets preprint, extended"}
    manager = manager_with(
        tmp_path, preprint | {"custom": {"identifiers": {"arXiv": "2101.00001"}}}
    )
    older = manager.add(
        {"title": "Widgets Preprint", "DOI": "10.1234/widgets"},
        type="article-journal",
        key="widgets2021",
    )
    newer = manager.add(identifier="arXiv:2101.00001", type="article-journal")
    assert older is not None and newer is not None
    assert older.id != newer.id

    manager.merge("widgets2021", newer.citation_key)

    folded = manager.find("widgets")[0]
    assert ("arxiv", "2101.00001") in folded.identifiers()


def test_top_level_model_keys_from_a_resolver_are_ignored(tmp_path: Path) -> None:
    manager = manager_with(tmp_path, FIELDS | {"aliases": ["stolen"], "provenance": {}})
    manager.add(identifier="arXiv:2101.00001", type="article-journal")

    reference = manager.find("preprint")[0]

    assert reference.aliases == []
    assert "aliases" not in reference.fields
    assert any("aliases" in note for note in manager.last_resolution.notes)


def test_a_resolver_returning_something_that_is_not_fields_is_reported(tmp_path: Path) -> None:
    class Broken:
        name = "broken"
        schemes = ("arxiv",)

        def resolve(self, identifier: str):
            return "not fields", None  # type: ignore[return-value]

    registry = Registry()
    registry.register("identifiers", stub_kind("arxiv"))
    registry.register("resolvers", Broken())
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    assert manager.add(identifier="arXiv:2101.00001") is None
    assert manager.last_resolution is not None
    assert "not fields" in (manager.last_resolution.error or "")
