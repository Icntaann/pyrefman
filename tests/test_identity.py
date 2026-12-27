"""Identity survives renames; keys stay unique across current keys and aliases."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from support import StubImporter, manager_with

from pyrefman import Reference, ReferenceManager
from pyrefman.adapters import RECORD_NAME, DefaultLayout
from pyrefman.core.importing import ImportedEntry
from pyrefman.core.patterns import PatternError

WIDGETS = {
    "title": "On Widgets",
    "author": [{"family": "Smith", "given": "Jane"}],
    "issued": {"date-parts": [[2020]]},
}


def test_a_custom_key_pattern_replaces_the_default(tmp_path: Path) -> None:
    manager = ReferenceManager(
        tmp_path,
        key_pattern=lambda reference, taken: f"{reference.authors()[0]}-{reference.year}-x",
    )

    reference = manager.add(WIDGETS, type="article-journal")

    assert reference.citation_key == "Smith-2020-x"


def test_a_callable_key_pattern_is_validated_but_not_normalized(tmp_path: Path) -> None:
    manager = ReferenceManager(
        tmp_path,
        key_pattern=lambda reference, taken: f"{reference.authors()[0]}-{reference.year}-x",
    )
    first = manager.add(WIDGETS, type="article-journal")
    second = manager.add(WIDGETS | {"title": "Widgets Revisited"}, type="article-journal")

    assert (first.citation_key, second.citation_key) == ("Smith-2020-x", "Smith-2020-xa")


@pytest.mark.parametrize("result", ["", "../escaped", "bad key"])
def test_a_callable_key_pattern_result_is_validated(tmp_path: Path, result: str) -> None:
    manager = ReferenceManager(tmp_path, key_pattern=lambda reference, taken: result)

    with pytest.raises(ValueError, match="invalid citation key"):
        manager.add(WIDGETS, type="article-journal")


def test_a_custom_key_pattern_sees_the_keys_already_taken(tmp_path: Path) -> None:
    def numbered(reference: Reference, taken: frozenset[str]) -> str:
        return f"widget{len(taken) + 1}"

    manager = ReferenceManager(tmp_path, key_pattern=numbered, unique_keys=False)
    first = manager.add(WIDGETS, type="article-journal")
    second = manager.add(WIDGETS | {"title": "Other"}, type="article-journal")

    assert (first.citation_key, second.citation_key) == ("widget1", "widget2")


def test_the_default_key_pattern_is_family_and_year(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)

    assert manager.key_pattern == "{family}{year}"


def test_a_key_pattern_format_string_uses_the_raw_fields(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, key_pattern="{given}.{family}-{year}-{type}")

    reference = manager.add(WIDGETS, type="article-journal")

    assert reference.citation_key == "jane.smith-2020-article-journal"


def test_a_key_pattern_reads_the_identity_field(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, key_pattern="{id}")

    reference = manager.add(WIDGETS, type="article-journal")

    assert reference.citation_key == reference.id.replace("-", "")[:16]


def test_a_key_pattern_normalizes_to_ascii_lowercase_key_characters(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, key_pattern="{family} ({year})")

    reference = manager.add(
        {
            "title": "On Widgets",
            "author": [{"family": "Müller", "given": "Anna"}],
            "issued": {"date-parts": [[2020]]},
        },
        type="article-journal",
    )

    assert reference.citation_key == "muller2020"


def test_a_key_pattern_keeps_allowed_key_punctuation(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, key_pattern="{family}-{year}")

    reference = manager.add(WIDGETS, type="article-journal")

    assert reference.citation_key == "smith-2020"


def test_a_key_pattern_that_starts_with_punctuation_is_refused(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, key_pattern="-{family}{year}")

    with pytest.raises(ValueError, match="invalid citation key"):
        manager.add(WIDGETS, type="article-journal")


def test_a_year_without_an_author_becomes_the_year(tmp_path: Path) -> None:
    reference = ReferenceManager(tmp_path).add(
        {"title": "Annual report", "issued": {"date-parts": [[2020]]}}, type="document"
    )

    assert reference.citation_key == "2020"


def test_an_empty_normalized_key_becomes_anon(tmp_path: Path) -> None:
    reference = ReferenceManager(tmp_path).add({"title": "Anonymous"}, type="document")

    assert reference.citation_key == "anon"


def test_a_key_pattern_cannot_use_the_key_field(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, key_pattern="{key}{year}")

    with pytest.raises(PatternError, match="available: family, given, id, type, year"):
        manager.add(WIDGETS, type="article-journal")


def test_the_key_pattern_setter_changes_the_next_derived_key(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.key_pattern = "{given}_{family}{year}"

    reference = manager.add(WIDGETS, type="article-journal")

    assert reference.citation_key == "jane_smith2020"
    assert manager.key_pattern == "{given}_{family}{year}"


def test_the_key_pattern_setter_accepts_a_callable(tmp_path: Path) -> None:
    def custom(reference: Reference, taken: frozenset[str]) -> str:
        return "fixed"

    manager = ReferenceManager(tmp_path)
    manager.key_pattern = custom

    assert manager.key_pattern is custom
    assert manager.add(WIDGETS, type="article-journal").citation_key == "fixed"


def test_an_explicit_key_overrides_the_key_pattern(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, key_pattern="{surname}{year}")
    reference = manager.add(WIDGETS, type="article-journal", key="smith2020")

    renamed = manager.rename("smith2020", "Smith-2020-x")

    assert reference.citation_key == "smith2020"
    assert renamed.citation_key == "Smith-2020-x"


def test_the_old_key_names_are_gone_from_the_public_api(tmp_path: Path) -> None:
    from pyrefman import core
    from pyrefman.core import keys

    assert not hasattr(ReferenceManager, "key_fn")
    assert not hasattr(core, "KeyFn")
    assert not hasattr(core, "default_key")
    assert not hasattr(keys, "KeyFn")
    assert not hasattr(keys, "default_key")
    assert not hasattr(keys, "family_name")
    with pytest.raises(TypeError):
        ReferenceManager(tmp_path, key_fn=lambda reference, taken: "x")


def test_renaming_keeps_the_identity_and_keeps_the_old_key_as_alias(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")

    renamed = manager.rename("smith2020", "smith-widgets-2020")

    assert renamed.id == created.id
    assert renamed.citation_key == "smith-widgets-2020"
    assert "smith2020" in renamed.aliases


def test_lookups_resolve_through_aliases(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.rename("smith2020", "smith-widgets-2020")

    assert [reference.id for reference in manager.find("smith2020")] == [created.id]


def test_renaming_back_to_an_alias_promotes_it(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.rename("smith2020", "smith-widgets-2020")

    renamed = manager.rename("smith-widgets-2020", "smith2020")

    assert renamed.citation_key == "smith2020"
    assert renamed.aliases == ["smith-widgets-2020"]


def test_a_rename_does_not_move_the_default_record(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")
    before = sorted(tmp_path.rglob(RECORD_NAME))

    manager.rename("smith2020", "smith-widgets-2020")

    assert sorted(tmp_path.rglob(RECORD_NAME)) == before, (
        "the default path follows identity, author and year"
    )
    reopened = ReferenceManager(tmp_path)
    found = reopened.find("smith-widgets-2020")
    assert [reference.id for reference in found] == [created.id]
    assert found[0].aliases == ["smith2020"]


def test_a_rename_moves_a_record_named_by_key(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, "{year}-{key}"))
    created = manager.add(WIDGETS, type="article-journal", key="smith2020")

    manager.rename("smith2020", "smith-widgets-2020")

    records = sorted(tmp_path.rglob(RECORD_NAME))
    assert [path.parent.name for path in records] == ["2020-smith-widgets-2020"]
    reopened = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, "{year}-{key}"))
    assert [reference.id for reference in reopened.find("smith-widgets-2020")] == [created.id]


def test_organize_repairs_a_key_derived_layout(tmp_path: Path) -> None:
    by_identity = ReferenceManager(tmp_path)
    created = by_identity.add(WIDGETS, type="article-journal", key="smith2020")
    by_key = ReferenceManager(tmp_path, layout=DefaultLayout(tmp_path, "{year}-{key}"))

    plan = by_key.organize(dry_run=True)

    assert plan.moved == 1, "the record sits where the old layout put it"
    assert not (tmp_path / "2020-smith2020").exists(), "a dry run moves nothing"
    assert by_key.organize().moved == 1
    assert [reference.id for reference in by_key.find("smith2020")] == [created.id]


def test_renaming_onto_a_taken_key_is_refused(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.add(WIDGETS | {"title": "Widgets Revisited"}, type="article-journal", key="smith2021")

    with pytest.raises(ValueError, match="smith2021"):
        manager.rename("smith2020", "smith2021")

    assert manager.find("smith2020"), "the refused rename must leave the reference alone"


def test_a_key_cannot_escape_the_library(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")

    with pytest.raises(ValueError, match="invalid citation key"):
        manager.rename("smith2020", "../../escaped")


def test_a_new_key_cannot_reuse_an_existing_alias(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.rename("smith2020", "smith-widgets-2020")

    second = manager.add(
        WIDGETS | {"title": "Widgets Revisited"}, type="article-journal", key="smith2020"
    )

    assert second.citation_key != "smith2020"


def test_the_alias_is_stored_in_the_record(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    manager.rename("smith2020", "smith-widgets-2020")

    document = yaml.safe_load(next(tmp_path.rglob(RECORD_NAME)).read_text(encoding="utf-8"))

    assert document["citation-key"] == "smith-widgets-2020"
    assert document["custom"]["refman"]["aliases"] == ["smith2020"]


def test_the_default_key_pattern_transliterates_umlauts(tmp_path: Path) -> None:
    manager = ReferenceManager(tmp_path)

    reference = manager.add(
        {"title": "Ein Aufsatz", "author": [{"family": "Müller", "given": "Anna"}]},
        type="article-journal",
    )

    assert reference.citation_key == "muller"


def test_two_dblp_keys_differing_only_in_case_are_two_works(tmp_path: Path) -> None:
    entries = [
        ImportedEntry(
            key="one",
            type="paper-conference",
            fields={"title": "One"},
            custom={"identifiers": {"dblp": "conf/nips/ABC"}},
        ),
        ImportedEntry(
            key="two",
            type="paper-conference",
            fields={"title": "Two"},
            custom={"identifiers": {"dblp": "conf/nips/abc"}},
        ),
    ]
    manager = manager_with(
        tmp_path, StubImporter(name="stub", extensions=(".txt",), entries=entries)
    )
    source = tmp_path / "in.txt"
    source.write_text("", encoding="utf-8")

    report = manager.import_from(source)

    assert len(report.added) == 2, report.warnings
    assert len(manager.find("")) == 2
