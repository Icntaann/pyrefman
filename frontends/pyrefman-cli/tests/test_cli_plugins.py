"""The plugins command lists what answers and reports load warnings."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from cli_support import new_library, use_registry
from pyrefman_cli import cli as cli_module
from pyrefman_cli import main

from pyrefman.plugins import Registry

#: Frozen copy of the CLI's seven-group order. AGENTS.md requires every mapping table to
#: keep a literal test-side copy so a changed row or order fails here.
GROUPS = (
    "importers",
    "sources",
    "exporters",
    "resolvers",
    "layouts",
    "repositories",
    "identifiers",
)


def _populated_registry() -> Registry:
    """A registry naming a plugin in six groups, leaving one group empty."""
    registry = Registry()
    registry.register("importers", SimpleNamespace(name="ris"))
    registry.register("importers", SimpleNamespace(name="bibtex"))
    registry.register("sources", SimpleNamespace(name="zotero"))
    registry.register("exporters", SimpleNamespace(name="csl-yaml"))
    registry.register("resolvers", SimpleNamespace(name="crossref", schemes=("doi",)))
    registry.register("layouts", SimpleNamespace(name="default"))
    registry.register("repositories", SimpleNamespace(name="directory"))
    registry.register("identifiers", SimpleNamespace(scheme="doi"))
    return registry


def _warning_registry(warning: str) -> Registry:
    """A registry carrying one load warning and no plugins."""
    registry = Registry()
    registry.warnings.append(warning)
    return registry


def test_plugin_groups_table_contract_matches_the_frozen_literal() -> None:
    assert cli_module.PLUGIN_GROUPS == GROUPS


def test_plugins_text_lists_all_seven_groups_and_installed_names(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    library = new_library(tmp_path)
    use_registry(monkeypatch, _populated_registry())

    code = main(["--library", str(library), "plugins"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert lines[:7] == [
        "importers: bibtex, ris",
        "sources: zotero",
        "exporters: csl-yaml",
        "resolvers: crossref",
        "layouts: default",
        "repositories: directory",
        "identifiers: doi",
    ]
    assert lines[7:] == ["warnings: none"]


def test_plugins_text_keeps_an_empty_group(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    registry = Registry()
    registry.register("importers", SimpleNamespace(name="bibtex"))
    use_registry(monkeypatch, registry)

    code = main(["--library", str(library), "plugins"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert lines[0] == "importers: bibtex"
    assert lines[1:7] == [
        "sources: (none)",
        "exporters: (none)",
        "resolvers: (none)",
        "layouts: (none)",
        "repositories: (none)",
        "identifiers: (none)",
    ]


def test_plugins_json_has_exactly_the_seven_group_keys_and_warnings(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    library = new_library(tmp_path)
    use_registry(monkeypatch, _populated_registry())

    code = main(["--library", str(library), "--json", "plugins"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    document = json.loads(captured.out)
    assert set(document) == {"plugins", "warnings"}
    assert set(document["plugins"]) == set(GROUPS)
    assert document["plugins"] == {
        "importers": ["bibtex", "ris"],
        "sources": ["zotero"],
        "exporters": ["csl-yaml"],
        "resolvers": ["crossref"],
        "layouts": ["default"],
        "repositories": ["directory"],
        "identifiers": ["doi"],
    }
    assert document["warnings"] == []


def test_plugins_json_keeps_empty_groups_as_empty_lists(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    library = new_library(tmp_path)
    use_registry(monkeypatch, Registry())

    code = main(["--library", str(library), "plugins", "--json"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    document = json.loads(captured.out)
    assert set(document["plugins"]) == set(GROUPS)
    assert all(names == [] for names in document["plugins"].values())
    assert document["warnings"] == []


def test_plugins_text_prints_load_warnings_and_routes_them_to_stderr(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    library = new_library(tmp_path)
    warning = "pyrefman.importers:broken failed to load (boom)"
    use_registry(monkeypatch, _warning_registry(warning))

    code = main(["--library", str(library), "plugins"])

    captured = capsys.readouterr()
    assert code == 0
    assert f"warning: {warning}\n" in captured.err
    assert captured.err.count(warning) == 1
    assert "warnings:" in captured.out
    assert f"  {warning}" in captured.out


def test_plugins_json_reports_warnings_in_document_and_on_stderr(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    library = new_library(tmp_path)
    warning = "pyrefman.identifiers:doi is already owned by Fake; ignored"
    use_registry(monkeypatch, _warning_registry(warning))

    code = main(["--library", str(library), "--json", "plugins"])

    captured = capsys.readouterr()
    assert code == 0
    document = json.loads(captured.out)
    assert set(document) == {"plugins", "warnings"}
    assert document["warnings"] == [warning]
    lines = captured.err.splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0]) == {"warning": warning}


def test_plugins_missing_library_exits_3_with_library(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "missing"

    code = main(["--library", str(target), "plugins"])

    captured = capsys.readouterr()
    assert code == 3
    assert captured.out == ""
    assert not target.exists()
    assert "library" in captured.err.lower()


def test_plugins_missing_library_under_json_is_a_library_error_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "missing"

    code = main(["--library", str(target), "--json", "plugins"])

    captured = capsys.readouterr()
    assert code == 3
    assert captured.out == ""
    payload = json.loads(captured.err.splitlines()[0])
    assert payload["error"]["code"] == "library"
    assert not target.exists()
