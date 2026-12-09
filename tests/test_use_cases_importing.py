"""The importing collaborator's own contract.

The subject is ``use_cases.importing.Importing`` driven through the context it is given and
the importer a stub registry provides, not the façade: ``ReferenceManager.import_from`` is
covered by the façade suites, and a test through it could not say which half skipped a file.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from support import StubImporter, context_at, paper, write

from pyrefman.core.importing import ImportedEntry
from pyrefman.plugins import Registry
from pyrefman.use_cases.importing import Importing
from pyrefman.use_cases.records import Records


def test_the_importer_that_claims_the_file_fills_the_store(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("importers", StubImporter(name="fake"))
    context = context_at(tmp_path / "library", registry)

    report = Importing(context, Records(context)).import_from(paper(tmp_path))

    stored = context.repository.all()
    assert report.added == [stored[0].id]
    assert [(reference.citation_key, reference.title) for reference in stored] == [
        ("fake", "record")
    ]


def test_an_unknown_format_name_lists_the_importers_that_exist(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("importers", StubImporter(name="fake"))
    context = context_at(tmp_path / "library", registry)

    with pytest.raises(ValueError, match="no importer named 'nope': known importers are fake"):
        Importing(context, Records(context)).import_from(paper(tmp_path), fmt="nope")


def test_a_file_no_importer_can_claim_is_skipped_with_its_reason(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("importers", StubImporter(name="alpha", extensions=(".txt",)))
    registry.register("importers", StubImporter(name="beta", extensions=(".txt",)))
    context = context_at(tmp_path / "library", registry)
    contested = write(tmp_path, "in.txt", "")

    report = Importing(context, Records(context)).import_from(contested)

    assert (report.added, report.skipped) == ([], [str(contested)])
    assert report.warnings == ["in.txt: empty file under a contested suffix; skipped"]


def test_a_warning_about_one_entry_is_prefixed_with_its_key_and_indexed(tmp_path: Path) -> None:
    registry = Registry()
    registry.register(
        "importers",
        StubImporter(
            name="fake",
            entries=[
                ImportedEntry(
                    key="smith2020",
                    type="article",
                    fields={"title": "record"},
                    warnings=("no year; left blank",),
                )
            ],
        ),
    )
    context = context_at(tmp_path / "library", registry)

    report = Importing(context, Records(context)).import_from(paper(tmp_path))

    assert report.warnings == ["smith2020: no year; left blank"]
    assert report.record_warnings == {"smith2020": ["smith2020: no year; left blank"]}


def test_a_key_the_store_cannot_use_is_generated_and_reported_under_the_new_key(
    tmp_path: Path,
) -> None:
    registry = Registry()
    registry.register(
        "importers",
        StubImporter(
            name="fake",
            entries=[ImportedEntry(key="a/b", type="article", fields={"title": "record"})],
        ),
    )
    context = context_at(tmp_path / "library", registry)

    report = Importing(context, Records(context)).import_from(paper(tmp_path))

    (stored,) = context.repository.all()
    assert stored.citation_key != "a/b"
    assert report.record_warnings[stored.citation_key] == report.warnings
    assert "a/b" in report.warnings[0], "the key that was refused is still named"


def test_an_entry_the_store_already_holds_is_merged_not_added(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("importers", StubImporter(name="fake"))
    context = context_at(tmp_path / "library", registry)
    existing = Records(context).add({"title": "record"}, key="smith2020")

    report = Importing(context, Records(context)).import_from(paper(tmp_path))

    assert (report.added, report.merged) == ([], [existing.id])
    assert len(context.repository.all()) == 1
