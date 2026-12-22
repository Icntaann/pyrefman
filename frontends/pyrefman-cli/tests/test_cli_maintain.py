"""The command line's mutating and maintenance commands."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from cli_support import add_reference, new_library
from pyrefman_cli import main

from pyrefman import ReferenceManager


def test_rename_reports_the_renamed_reference_like_show(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "rename", "smith2020", "smith2021"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert "key: smith2021" in captured.out
    assert "title: On Widgets" in captured.out
    [reference] = ReferenceManager(library).find("")
    assert reference.citation_key == "smith2021"
    assert reference.aliases == ["smith2020"]


def test_rename_keeps_the_old_key_resolvable_for_find_and_show(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")
    renamed = main(["--library", str(library), "rename", "smith2020", "smith2021"])
    capsys.readouterr()

    found = main(["--library", str(library), "find", "smith2020"])
    find_captured = capsys.readouterr()
    shown = main(["--library", str(library), "show", "smith2021"])
    show_captured = capsys.readouterr()

    assert renamed == 0
    assert found == 0
    assert [line.split("  ", 1)[0] for line in find_captured.out.splitlines()] == ["smith2021"]
    assert shown == 0
    assert "key: smith2021" in show_captured.out
    assert "title: On Widgets" in show_captured.out


def test_rename_json_reports_the_reference_document(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "--json", "rename", "smith2020", "smith2021"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    document = json.loads(captured.out)
    assert set(document) == {
        "id",
        "citation_key",
        "type",
        "fields",
        "aliases",
        "collections",
        "attachments",
    }
    assert document["citation_key"] == "smith2021"
    assert document["aliases"] == ["smith2020"]
    assert document["fields"]["title"] == "On Widgets"


def test_rename_missing_key_exits_1_not_found(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "rename", "missing", "smith2021"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert captured.err.startswith("error: ")
    assert "missing" in captured.err


def test_rename_missing_key_under_json_is_a_not_found_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "--json", "rename", "missing", "smith2021"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    payload = json.loads(captured.err.splitlines()[0])
    assert payload["error"]["code"] == "not_found"
    assert "missing" in payload["error"]["message"]


@pytest.mark.parametrize(
    ("new_key", "reason"),
    [("doe2021", "already taken"), ("bad/key", "invalid citation key")],
)
def test_rename_refusal_exits_1_failed_with_reason(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    new_key: str,
    reason: str,
) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    add_reference(manager, "smith2020")
    add_reference(manager, "doe2021", title="On Gears", family="Doe", year=2021)

    code = main(["--library", str(library), "rename", "smith2020", new_key])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert captured.err.startswith("error: ")
    assert reason in captured.err
    keys = sorted(reference.citation_key for reference in ReferenceManager(library).find(""))
    assert keys == ["doe2021", "smith2020"]


def test_rename_refusal_under_json_is_a_failed_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    add_reference(manager, "smith2020")
    add_reference(manager, "doe2021", title="On Gears", family="Doe", year=2021)

    code = main(["--library", str(library), "--json", "rename", "smith2020", "doe2021"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    payload = json.loads(captured.err.splitlines()[0])
    assert payload["error"]["code"] == "failed"
    assert "already taken" in payload["error"]["message"]
