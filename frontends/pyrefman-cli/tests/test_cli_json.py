"""The command line's JSON output, JSON Lines diagnostics and warning routing."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from cli_support import add_reference, new_library
from pyrefman_cli import main
from pyrefman_cli.serialize import jsonable

from pyrefman import ReferenceManager


def _break_registry(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make the default registry report one plugin problem at manager construction."""
    from pyrefman import api
    from pyrefman.plugins import Registry

    def broken_registry() -> Registry:
        registry = Registry()
        registry.warnings.append("plugin failed to load: test")
        return registry

    monkeypatch.setattr(api, "default_registry", broken_registry)


@pytest.mark.parametrize(
    "argv",
    [
        ["--library", "LIB", "--json", "find"],
        ["--library", "LIB", "find", "--json"],
        ["find", "--library", "LIB", "--json"],
        ["find", "--json", "--library", "LIB"],
    ],
)
def test_library_and_json_work_before_and_after_the_subcommand(
    argv: list[str], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main([part.replace("LIB", str(library)) for part in argv])

    captured = capsys.readouterr()
    assert code == 0
    assert json.loads(captured.out) == [
        {
            "id": json.loads(captured.out)[0]["id"],
            "citation_key": "smith2020",
            "type": "article-journal",
            "fields": {
                "title": "On Widgets",
                "author": [{"family": "Smith", "given": "Jane"}],
                "issued": {"date-parts": [[2020]]},
            },
            "aliases": [],
            "collections": [],
            "attachments": [],
        }
    ]
    assert captured.err == ""


def test_show_json_has_exact_reference_and_attachment_keys(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    add_reference(manager, "smith2020", collections=["Reading list", "Science/Biology"])
    source = tmp_path / "widgets.pdf"
    source.write_bytes(b"%PDF widgets")
    attachment = manager.attach("smith2020", source, origin="download")

    code = main(["--library", str(library), "--json", "show", "smith2020"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    document: dict[str, Any] = json.loads(captured.out)
    assert set(document) == {
        "id",
        "citation_key",
        "type",
        "fields",
        "aliases",
        "collections",
        "attachments",
    }
    assert document["citation_key"] == "smith2020"
    assert document["type"] == "article-journal"
    assert document["fields"] == {
        "title": "On Widgets",
        "author": [{"family": "Smith", "given": "Jane"}],
        "issued": {"date-parts": [[2020]]},
    }
    assert document["aliases"] == []
    assert document["collections"] == ["Reading list", "Science/Biology"]
    assert document["attachments"] == [
        {
            "path": attachment.path,
            "sha256": attachment.sha256,
            "added": attachment.added,
            "origin": "download",
            "managed": attachment.managed,
        }
    ]
    assert set(document["attachments"][0]) == {
        "path",
        "sha256",
        "added",
        "origin",
        "managed",
    }


def test_find_json_is_a_list_of_reference_documents(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    add_reference(manager, "smith2020", title="Widgets")
    add_reference(manager, "doe2021", title="Gadgets", family="Doe")

    code = main(["--library", str(library), "--json", "find"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    documents = json.loads(captured.out)
    assert [document["citation_key"] for document in documents] == ["doe2021", "smith2020"]
    assert [set(document) for document in documents] == [
        {"id", "citation_key", "type", "fields", "aliases", "collections", "attachments"},
        {"id", "citation_key", "type", "fields", "aliases", "collections", "attachments"},
    ]


def test_find_without_matches_json_prints_an_empty_list(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "--json", "find", "nomatch"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "[]\n"
    assert captured.err == ""


def test_library_error_with_json_is_a_json_line(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("PYREFMAN_LIBRARY", raising=False)

    code = main(["--json", "find"])

    captured = capsys.readouterr()
    assert code == 3
    assert captured.out == ""
    lines = captured.err.splitlines()
    assert len(lines) == 1
    payload = json.loads(lines[0])
    assert payload == {"error": {"code": "library", "message": payload["error"]["message"]}}


def test_query_syntax_error_with_json_is_a_json_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)

    code = main(["--json", "--library", str(library), "find", "author:"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    payload = json.loads(captured.err.splitlines()[0])
    assert payload["error"]["code"] == "usage"
    assert "author" in payload["error"]["message"]


def test_show_missing_key_with_json_is_not_found(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--json", "--library", str(library), "show", "missing"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    payload = json.loads(captured.err.splitlines()[0])
    assert payload["error"]["code"] == "not_found"
    assert "missing" in payload["error"]["message"]


def test_show_ambiguous_key_with_json_is_failed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library, unique_keys=False)
    add_reference(manager, "dup", title="First")
    add_reference(manager, "dup", title="Second")
    manager.rename("dup", "other")

    code = main(["--json", "--library", str(library), "show", "dup"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    payload = json.loads(captured.err.splitlines()[0])
    assert payload["error"]["code"] == "failed"
    assert "dup" in payload["error"]["message"]
    assert "other" in payload["error"]["message"]


def test_plain_error_is_plain_text(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    library = new_library(tmp_path)

    code = main(["--library", str(library), "show", "missing"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.err.startswith("error: ")
    with pytest.raises(json.JSONDecodeError):
        json.loads(captured.err)


def test_construction_warnings_are_json_lines_and_keep_exit_zero(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")
    _break_registry(monkeypatch)

    code = main(["--library", str(library), "--json", "find"])

    captured = capsys.readouterr()
    assert code == 0
    assert json.loads(captured.out)[0]["citation_key"] == "smith2020"
    lines = captured.err.splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0]) == {"warning": "plugin failed to load: test"}
    assert "UserWarning" not in captured.err


def test_construction_warnings_are_plain_text_without_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    _break_registry(monkeypatch)

    code = main(["--library", str(library), "find"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == ""
    assert captured.err == "warning: plugin failed to load: test\n"


@dataclass
class _NestedReport:
    where: Path
    count: int


@dataclass
class _Report:
    added: list[str]
    nested: _NestedReport
    _hidden: str = "not public"


def test_jsonable_serializes_report_dataclasses_with_public_fields_and_paths() -> None:
    report = _Report(
        added=["smith2020"],
        nested=_NestedReport(where=Path("2020-smith2020/widgets.pdf"), count=2),
    )

    assert jsonable(report) == {
        "added": ["smith2020"],
        "nested": {"where": "2020-smith2020/widgets.pdf", "count": 2},
    }
