"""The filing a Zotero user did survives the import as the record's Collections.

Zotero stores membership in ``collectionItems`` and the hierarchy in
``collections.parentCollectionID``; a membership is one full path such as
``Konferenzen/2024``, never a leaf name and never inherited. Every expected value below is
a literal from the collection fixture, not a value the reader computes.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import zotero_support as support
from pyrefman_zotero import ZoteroSource

from pyrefman import ReferenceManager
from pyrefman.plugins import default_registry


def records_by_title(data_directory: Path):
    """The records a read made, keyed by title."""
    records = ZoteroSource(data_directory).read().records
    return {record.fields["title"]: record for record in records}


def test_an_item_filed_in_a_parent_and_its_child_carries_both_full_paths(
    tmp_path: Path,
) -> None:
    data_directory = support.build_collection_data_directory(tmp_path / "data")

    records = records_by_title(data_directory)

    assert records["On the Origin of Species"].collections == (
        "Konferenzen",
        "Konferenzen/2024",
        "Leseliste",
    )


def test_an_item_in_the_parent_collection_alone_carries_only_the_parent(
    tmp_path: Path,
) -> None:
    data_directory = support.build_collection_data_directory(tmp_path / "data")

    records = records_by_title(data_directory)

    assert records["Marbury v. Madison"].collections == ("Konferenzen",)


def test_an_item_filed_in_the_child_alone_does_not_inherit_the_parent(
    tmp_path: Path,
) -> None:
    data_directory = support.build_collection_data_directory(tmp_path / "data")

    records = records_by_title(data_directory)

    assert records["Only in the Child"].collections == ("Konferenzen/2024",)


def test_a_group_item_carries_its_group_collection(tmp_path: Path) -> None:
    data_directory = support.build_collection_data_directory(tmp_path / "data")

    records = records_by_title(data_directory)

    assert records["A Conference Paper"].collections == ("Lesekreis",)


def test_a_collection_in_the_trash_contributes_no_membership_and_costs_no_other(
    tmp_path: Path,
) -> None:
    data_directory = support.build_collection_data_directory(tmp_path / "data")

    records = records_by_title(data_directory)

    assert all("Alt" not in record.collections for record in records.values())
    assert records["On the Origin of Species"].collections == (
        "Konferenzen",
        "Konferenzen/2024",
        "Leseliste",
    )


def test_a_child_file_reaches_the_record_that_carries_the_memberships(
    tmp_path: Path,
) -> None:
    data_directory = support.build_collection_data_directory(tmp_path / "data")
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))

    manager.import_source("zotero")

    (reference,) = [
        record for record in manager.find("") if record.title == "On the Origin of Species"
    ]
    assert reference.collections == ["Konferenzen", "Konferenzen/2024", "Leseliste"]
    assert sorted(Path(attachment.path).name for attachment in reference.attachments) == [
        "child.pdf"
    ]


def test_a_file_record_carries_its_own_membership(tmp_path: Path) -> None:
    data_directory = support.build_collection_data_directory(tmp_path / "data")
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))

    report = manager.import_source("zotero")

    (reference,) = [record for record in manager.find("") if record.title == "paper.pdf"]
    assert reference.collections == ["Leseliste"]
    assert reference.id in report.file_records


def test_a_standalone_note_carries_its_own_membership(tmp_path: Path) -> None:
    data_directory = support.build_collection_data_directory(tmp_path / "data")
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))

    report = manager.import_source("zotero")

    (reference,) = [record for record in manager.find("") if record.title == "NOTE0001-note.md"]
    assert reference.collections == ["Leseliste"]
    assert reference.id in report.file_records


def test_ignore_stores_no_membership_and_the_report_counts_what_was_dropped(
    tmp_path: Path,
) -> None:
    data_directory = support.build_collection_data_directory(tmp_path / "data")
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))

    report = manager.import_source("zotero", collections="ignore")

    origin = next(
        record for record in manager.find("") if record.title == "On the Origin of Species"
    )
    assert origin.collections == []
    assert f"{origin.citation_key}: 3 collections dropped" in report.warnings
    assert all(record.collections == [] for record in manager.find(""))


def test_a_collection_holding_no_item_creates_no_record_and_no_directory(
    tmp_path: Path,
) -> None:
    data_directory = support.build_collection_data_directory(tmp_path / "data")
    library = tmp_path / "library"
    manager = support.manager_at(library, ZoteroSource(data_directory))

    manager.import_source("zotero")

    assert [record.title for record in manager.find("Leer")] == []
    assert all("Leer" not in record.collections for record in manager.find(""))
    assert not [path for path in library.rglob("*") if "Leer" in path.parts]


def test_collections_never_reach_a_csl_bibtex_or_ris_export(tmp_path: Path) -> None:
    data_directory = support.build_collection_data_directory(tmp_path / "data")
    registry = default_registry()
    registry.register("sources", ZoteroSource(data_directory))
    manager = ReferenceManager(tmp_path / "library", registry=registry)
    manager.import_source("zotero")

    for fmt, name in (("csl-yaml", "out.yaml"), ("bibtex", "out.bib"), ("ris", "out.ris")):
        written = manager.export_to(tmp_path / name, fmt=fmt)
        text = written.read_text(encoding="utf-8")
        assert "On the Origin of Species" in text, fmt
        assert "Konferenzen" not in text, fmt
        assert "Leseliste" not in text, fmt
        assert "Lesekreis" not in text, fmt


def test_importing_writes_nothing_back_into_zoteros_database(tmp_path: Path) -> None:
    data_directory = support.build_collection_data_directory(tmp_path / "data")
    before = hashlib.sha256(support.database(data_directory).read_bytes()).hexdigest()
    support.database(data_directory).chmod(0o444)
    manager = support.manager_at(tmp_path / "library", ZoteroSource(data_directory))

    manager.import_source("zotero")

    after = hashlib.sha256(support.database(data_directory).read_bytes()).hexdigest()
    assert after == before
