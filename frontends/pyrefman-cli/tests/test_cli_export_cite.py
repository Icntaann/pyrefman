"""The command line's export and cite commands."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from cli_support import add_reference, new_library
from pyrefman_cli import main

from pyrefman import ReferenceManager


def test_export_writes_through_the_selected_exporter(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")
    destination = tmp_path / "out.bib"

    code = main(["--library", str(library), "export", str(destination), "--fmt", "bibtex"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert captured.out == f"{destination}\n"
    assert destination.is_file()
    text = destination.read_text(encoding="utf-8")
    assert "smith2020" in text
    assert "On Widgets" in text
    other = ReferenceManager(tmp_path / "other")
    report = other.import_from(destination, fmt="bibtex")
    assert len(report.added) == 1
    reimported = other.find("")[0]
    assert reimported.citation_key == "smith2020"
    assert reimported.title == "On Widgets"


def test_export_json_writes_the_result_path_as_a_json_string(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")
    destination = tmp_path / "out.bib"

    code = main(
        [
            "--library",
            str(library),
            "--json",
            "export",
            str(destination),
            "--fmt",
            "bibtex",
        ]
    )

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert json.loads(captured.out) == str(destination)
    assert destination.is_file()


def test_export_unknown_format_exits_2_usage(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")
    destination = tmp_path / "out.unknown"

    code = main(["--library", str(library), "export", str(destination), "--fmt", "nope"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert "no exporter" in captured.err
    assert not destination.exists()


def test_export_unknown_format_under_json_is_a_usage_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")
    destination = tmp_path / "out.unknown"

    code = main(
        [
            "--library",
            str(library),
            "--json",
            "export",
            str(destination),
            "--fmt",
            "nope",
        ]
    )

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    payload = json.loads(captured.err.splitlines()[0])
    assert payload["error"]["code"] == "usage"
    assert "no exporter" in payload["error"]["message"]


def test_cite_defaults_to_author_year(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "cite", "smith2020"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "Smith (2020)\n"
    assert captured.err == ""


def test_cite_numeric_style_prints_the_library_position(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    add_reference(manager, "smith2020", title="On Widgets", family="Smith", year=2020)
    add_reference(manager, "doe2021", title="On Gears", family="Doe", year=2021)

    code = main(["--library", str(library), "cite", "smith2020", "--style", "numeric"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "[2]\n"
    assert captured.err == ""


def test_cite_json_reports_the_citation_string(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "--json", "cite", "smith2020"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert json.loads(captured.out) == "Smith (2020)"


def test_cite_unknown_style_exits_2_usage(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "cite", "smith2020", "--style", "apa"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert "unknown citation style" in captured.err
    assert "apa" in captured.err


def test_cite_unknown_style_under_json_is_a_usage_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(
        [
            "--library",
            str(library),
            "--json",
            "cite",
            "smith2020",
            "--style",
            "apa",
        ]
    )

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    payload = json.loads(captured.err.splitlines()[0])
    assert payload["error"]["code"] == "usage"


def test_cite_missing_key_exits_1_not_found(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "cite", "missing"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert "missing" in captured.err


def test_cite_missing_key_under_json_is_a_not_found_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "--json", "cite", "missing"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    payload = json.loads(captured.err.splitlines()[0])
    assert payload["error"]["code"] == "not_found"
    assert "missing" in payload["error"]["message"]
