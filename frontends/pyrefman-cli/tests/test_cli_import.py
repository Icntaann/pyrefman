"""The command line's import command."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from cli_support import (
    StubImporter,
    StubResolver,
    StubSource,
    new_library,
    stub_doi_kind,
    use_registry,
)
from pyrefman_cli import main

from pyrefman import ReferenceManager
from pyrefman.core.importing import ImportedEntry, SourceRecord
from pyrefman.plugins import Registry

WIDGETS = {
    "title": "On Widgets",
    "author": [{"family": "Smith", "given": "Jane"}],
    "issued": {"date-parts": [[2020]]},
}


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


def test_import_with_fmt_selects_that_importer_over_the_suffix(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    source = tmp_path / "refs.two"
    source.write_text("ignored", encoding="utf-8")
    chosen = StubImporter(
        name="one",
        extensions=(".one",),
        entries=[ImportedEntry(key="smith2020", type="article", fields=WIDGETS)],
    )
    other = StubImporter(
        name="two",
        extensions=(".two",),
        entries=[ImportedEntry(key="other2020", type="article", fields={"title": "Other"})],
    )
    registry = Registry()
    registry.register("importers", chosen)
    registry.register("importers", other)
    use_registry(monkeypatch, registry)

    code = main(["--library", str(library), "import", str(source), "--fmt", "one"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert chosen.loads == [source]
    assert other.loads == []
    references = ReferenceManager(library, registry=Registry()).find("")
    assert [reference.citation_key for reference in references] == ["smith2020"]


def test_import_enrich_resolves_supplied_identifiers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    source = tmp_path / "refs.two"
    source.write_text("ignored", encoding="utf-8")
    importer = StubImporter(
        name="two",
        extensions=(".two",),
        entries=[
            ImportedEntry(
                key="smith2020",
                type="article-journal",
                fields=WIDGETS | {"DOI": "10.1234/widgets"},
            )
        ],
    )
    resolver = StubResolver(
        name="crossref",
        fields=WIDGETS | {"DOI": "10.1234/widgets"},
    )
    registry = Registry()
    registry.register("importers", importer)
    registry.register("identifiers", stub_doi_kind())
    registry.register("resolvers", resolver)
    use_registry(monkeypatch, registry)

    code = main(["--library", str(library), "import", str(source), "--enrich"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert resolver.seen == ["10.1234/widgets"]
    assert len(ReferenceManager(library, registry=Registry()).find("")) == 1


def test_import_no_enrich_skips_resolution(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    source = tmp_path / "refs.two"
    source.write_text("ignored", encoding="utf-8")
    importer = StubImporter(
        name="two",
        extensions=(".two",),
        entries=[
            ImportedEntry(
                key="smith2020",
                type="article-journal",
                fields=WIDGETS | {"DOI": "10.1234/widgets"},
            )
        ],
    )
    resolver = StubResolver(
        name="crossref",
        fields=WIDGETS | {"DOI": "10.1234/widgets"},
    )
    registry = Registry()
    registry.register("importers", importer)
    registry.register("identifiers", stub_doi_kind())
    registry.register("resolvers", resolver)
    use_registry(monkeypatch, registry)

    code = main(["--library", str(library), "import", str(source), "--no-enrich"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert resolver.seen == []
    assert len(ReferenceManager(library, registry=Registry()).find("")) == 1


def test_import_source_stores_collections(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    source = StubSource(
        name="fake",
        records=[
            SourceRecord(
                fields=WIDGETS,
                origin="fake",
                key="smith2020",
                type="article-journal",
                collections=("Konferenzen/2024",),
            )
        ],
    )
    registry = Registry()
    registry.register("sources", source)
    use_registry(monkeypatch, registry)

    code = main(["--library", str(library), "import", "--source", "fake"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert source.reads == 1
    reference = ReferenceManager(library, registry=Registry()).find("")[0]
    assert reference.collections == ["Konferenzen/2024"]
    assert "source: fake" in captured.out
    assert "added: 1" in captured.out


def test_import_source_ignore_drops_collections_and_warns(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    source = StubSource(
        name="fake",
        records=[
            SourceRecord(
                fields=WIDGETS,
                origin="fake",
                key="smith2020",
                type="article-journal",
                collections=("Konferenzen/2024",),
            )
        ],
    )
    registry = Registry()
    registry.register("sources", source)
    use_registry(monkeypatch, registry)

    code = main(
        [
            "--library",
            str(library),
            "import",
            "--source",
            "fake",
            "--collections",
            "ignore",
        ]
    )

    captured = capsys.readouterr()
    assert code == 0
    assert "warning: smith2020: 1 collection dropped\n" == captured.err
    reference = ReferenceManager(library, registry=Registry()).find("")[0]
    assert reference.collections == []
    assert "record_warnings:\n  smith2020: 1\n" in captured.out


def test_import_source_json_reports_source_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    source = StubSource(
        name="fake",
        records=[
            SourceRecord(fields=WIDGETS, origin="fake", key="smith2020", type="article-journal")
        ],
    )
    registry = Registry()
    registry.register("sources", source)
    use_registry(monkeypatch, registry)

    code = main(["--library", str(library), "--json", "import", "--source", "fake"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    document = json.loads(captured.out)
    reference = ReferenceManager(library, registry=Registry()).find("")[0]
    assert document["source"] is None
    assert document["source_name"] == "fake"
    assert document["added"] == [reference.id]


def test_import_rejects_a_path_and_source_together(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    source = tmp_path / "refs.one"
    source.write_text("ignored", encoding="utf-8")
    use_registry(monkeypatch, Registry())

    code = main(["--library", str(library), "import", str(source), "--source", "fake"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert "not both" in captured.err
    assert ReferenceManager(library, registry=Registry()).find("") == []


def test_import_requires_a_path_or_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    use_registry(monkeypatch, Registry())

    code = main(["--library", str(library), "import"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert "PATH or --source" in captured.err


def test_import_usage_error_under_json_is_a_json_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    use_registry(monkeypatch, Registry())

    code = main(["--library", str(library), "--json", "import"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    payload = json.loads(captured.err.splitlines()[0])
    assert payload["error"]["code"] == "usage"


def test_import_report_json_has_public_fields_and_warnings_on_stderr(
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
                fields=WIDGETS,
                warnings=("entry warning",),
            )
        ],
        warnings=["file warning"],
    )
    registry = Registry()
    registry.register("importers", importer)
    use_registry(monkeypatch, registry)

    code = main(["--library", str(library), "--json", "import", str(source)])

    captured = capsys.readouterr()
    assert code == 0
    document = json.loads(captured.out)
    reference = ReferenceManager(library, registry=Registry()).find("")[0]
    assert set(document) == {
        "source",
        "source_name",
        "added",
        "merged",
        "skipped",
        "files",
        "warnings",
        "file_records",
        "record_warnings",
    }
    assert document["source"] == str(source)
    assert document["source_name"] == ""
    assert document["added"] == [reference.id]
    assert document["merged"] == []
    assert document["skipped"] == []
    assert document["files"] == []
    assert document["warnings"] == ["file warning", "smith2020: entry warning"]
    assert document["file_records"] == []
    assert document["record_warnings"] == {"smith2020": ["smith2020: entry warning"]}
    warning_lines = [json.loads(line) for line in captured.err.splitlines()]
    assert warning_lines == [
        {"warning": "file warning"},
        {"warning": "smith2020: entry warning"},
    ]


def test_import_report_text_summary_and_plain_warning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    source = tmp_path / "refs.one"
    source.write_text("ignored", encoding="utf-8")
    importer = StubImporter(
        name="one",
        extensions=(".one",),
        entries=[ImportedEntry(key="smith2020", type="article-journal", fields=WIDGETS)],
        warnings=["file warning"],
    )
    registry = Registry()
    registry.register("importers", importer)
    use_registry(monkeypatch, registry)

    code = main(["--library", str(library), "import", str(source)])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == "warning: file warning\n"
    assert f"source: {source}" in captured.out
    assert "added: 1" in captured.out
    assert "warnings: 1" in captured.out
    assert "record_warnings: none" in captured.out


def test_import_unknown_source_exits_1_failed_with_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    use_registry(monkeypatch, Registry())

    code = main(["--library", str(library), "import", "--source", "missing"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert "no source named" in captured.err
    assert ReferenceManager(library, registry=Registry()).find("") == []
