"""CSL-JSON in both directions: the schema's data, and the shapes tools write."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pyrefman_csl import CslJsonExporter, CslJsonImporter, entries_from_text

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry

ITEM = {
    "id": "item-1",
    "type": "article-journal",
    "citation-key": "smith2020",
    "title": "On Widgets",
    "author": [{"family": "Smith", "given": "Jane"}],
    "issued": {"date-parts": [[2020]]},
    "DOI": "10.1234/widgets",
}


def manager_at(root: Path) -> ReferenceManager:
    registry = Registry()
    registry.register("importers", CslJsonImporter())
    registry.register("exporters", CslJsonExporter())
    return ReferenceManager(root, registry=registry)


def write(path: Path, document: object) -> Path:
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def test_an_array_of_items_imports(tmp_path: Path) -> None:
    second = {
        **ITEM,
        "id": "item-2",
        "citation-key": "doe2021",
        "title": "On Gadgets",
        "DOI": "10.5678/gadgets",
    }
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.json", [ITEM, second]))

    assert len(report.added) == 2, report.warnings
    assert [reference.citation_key for reference in manager.find("")] == ["smith2020", "doe2021"]


def test_the_wrapped_shape_imports_too(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.json", {"items": [ITEM]}))

    assert len(report.added) == 1, report.warnings


def test_a_single_item_object_imports(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.json", ITEM))

    assert len(report.added) == 1, report.warnings


def test_fields_and_type_come_across(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "in.json", [ITEM]))

    reference = manager.find("widgets")[0]
    assert reference.type == "article-journal"
    assert reference.fields["title"] == "On Widgets"
    assert reference.fields["DOI"] == "10.1234/widgets"
    assert reference.provenance["title"]["source"] == "csl-json"


def test_an_item_without_a_type_is_skipped_and_named(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.json", [{"title": "No type here"}]))

    assert report.added == []
    assert any("no type" in warning for warning in report.warnings)


def test_a_file_that_is_not_json_is_reported_not_raised(tmp_path: Path) -> None:
    path = tmp_path / "in.json"
    path.write_text("{not json", encoding="utf-8")
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(path)

    assert report.added == [] and report.skipped
    assert any("not JSON" in warning for warning in report.warnings)
    assert any("in.json" in warning for warning in report.warnings), (
        "a warning without the file name is useless in a directory import"
    )


def test_an_object_without_items_says_so(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.json", {"data": []}))

    assert report.added == []
    assert any("no items" in warning for warning in report.warnings)


def test_text_is_parsed_without_touching_a_file() -> None:
    entries, warnings = entries_from_text(json.dumps([ITEM]))

    assert warnings == []
    assert [entry.key for entry in entries] == ["smith2020"]
    assert entries[0].type == "article-journal"
    assert entries[0].fields["title"] == "On Widgets"


def test_a_custom_block_comes_across(tmp_path: Path) -> None:
    item = {
        **ITEM,
        "custom": {
            "refman": {"identifiers": {"arxiv": "2101.00001"}},
            "zotero": {"key": "ABCD"},
        },
    }
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.json", [item]))

    reference = manager.find("widgets")[0]
    assert reference.refman_extra["identifiers"] == {"arxiv": "2101.00001"}
    assert reference.foreign_custom == {"zotero": {"key": "ABCD"}}
    assert not any("custom block" in warning for warning in report.warnings)


def test_model_owned_custom_keys_are_not_taken_from_a_file(tmp_path: Path) -> None:
    item = {
        **ITEM,
        "custom": {"refman": {"aliases": ["old2020"], "attachments": []}},
    }
    manager = manager_at(tmp_path / "library")

    report = manager.import_from(write(tmp_path / "in.json", [item]))

    reference = manager.find("widgets")[0]
    assert reference.aliases == [], "a file may not make a record answer to other keys"
    assert any("aliases" in warning and "attachments" in warning for warning in report.warnings), (
        "both model-owned keys are named in one report line"
    )


def test_export_writes_the_array_the_schema_describes(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")
    manager.add(
        {"title": "Über Widgets", "author": [{"family": "Müller"}]},
        type="article-journal",
        key="muller2020",
    )

    written = manager.export_to(tmp_path / "out.json", fmt="csl-json")

    document = json.loads(written.read_text(encoding="utf-8"))
    assert isinstance(document, list) and len(document) == 1
    assert document[0]["title"] == "Über Widgets", "unicode stays readable"
    assert document[0]["citation-key"] == "muller2020"
    assert written.read_text(encoding="utf-8").endswith("\n")


def test_a_library_survives_a_round_trip(tmp_path: Path) -> None:
    source = manager_at(tmp_path / "source")
    source.add({"title": "On Widgets", "DOI": "10.1234/widgets"}, type="article", key="smith2020")
    exported = source.export_to(tmp_path / "out.json", fmt="csl-json")

    target = manager_at(tmp_path / "target")
    report = target.import_from(exported)

    assert len(report.added) == 1
    reference = target.find("widgets")[0]
    assert reference.citation_key == "smith2020"
    assert reference.fields["DOI"] == "10.1234/widgets"


def test_the_schema_keys_are_not_fields(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    manager.import_from(write(tmp_path / "in.json", [ITEM]))

    reference = manager.find("widgets")[0]
    for name in ("id", "type", "citation-key", "custom"):
        assert name not in reference.fields


def test_an_unknown_export_format_names_what_is_missing(tmp_path: Path) -> None:
    manager = manager_at(tmp_path / "library")

    with pytest.raises(ValueError, match="no exporter for 'ris'"):
        manager.export_to(tmp_path / "out.ris", fmt="ris")
