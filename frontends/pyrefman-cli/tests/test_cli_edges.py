"""Edge cases that keep the global option and query contracts closed."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from cli_support import add_reference, new_library
from pyrefman_cli import __version__, main

from pyrefman import ReferenceManager


def test_global_options_after_show_key(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["show", "smith2020", "--library", str(library), "--json"])

    captured = capsys.readouterr()
    assert code == 0
    assert '"citation_key": "smith2020"' in captured.out
    assert captured.err == ""


def test_a_query_starting_with_minus_is_passed_to_the_facade(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    add_reference(manager, "smith2020", title="Widgets", family="Smith")
    add_reference(manager, "doe2021", title="Gadgets", family="Doe")

    code = main(["--library", str(library), "find", "-author:smith"])

    captured = capsys.readouterr()
    assert code == 0
    assert [line.split("  ", 1)[0] for line in captured.out.splitlines()] == ["doe2021"]


def test_version_ignores_a_missing_library(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = tmp_path / "missing"

    code = main(["--library", str(missing), "--version"])

    captured = capsys.readouterr()
    assert code == 0
    assert __version__ in captured.out
    assert not missing.exists()


def test_an_empty_library_stays_empty_after_a_read(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)

    code = main(["--library", str(library), "find", "--json"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "[]\n"
    assert list(library.iterdir()) == []


def test_usage_error_with_json_after_the_command_is_a_json_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)

    code = main(["--library", str(library), "find", "--json", "--bogus"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    payload = json.loads(captured.err.splitlines()[0])
    assert payload["error"]["code"] == "usage"
