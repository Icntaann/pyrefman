"""The command line's import command."""

from __future__ import annotations

from pathlib import Path

import pytest
from cli_support import StubImporter, new_library, use_registry
from pyrefman_cli import main

from pyrefman import ReferenceManager
from pyrefman.core.importing import ImportedEntry
from pyrefman.plugins import Registry


def test_import_from_path_creates_records_and_reports_counts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    source = tmp_path / "refs.one"
    source.write_text("ignored", encoding="utf-8")
    importer = StubImporter(
        name="one",
        extensions=(".one",),
        entries=[
            ImportedEntry(
                key="smith2020",
                type="article-journal",
                fields={
                    "title": "On Widgets",
                    "author": [{"family": "Smith", "given": "Jane"}],
                    "issued": {"date-parts": [[2020]]},
                },
            )
        ],
    )
    registry = Registry()
    registry.register("importers", importer)
    use_registry(monkeypatch, registry)

    code = main(["--library", str(library), "import", str(source)])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert importer.loads == [source]
    references = ReferenceManager(library, registry=Registry()).find("")
    assert [reference.citation_key for reference in references] == ["smith2020"]
    assert references[0].title == "On Widgets"
    assert "added: 1" in captured.out
