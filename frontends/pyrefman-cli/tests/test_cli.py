"""The command line's text commands, library path and error exits."""

from __future__ import annotations

import runpy
import sys
from pathlib import Path

import pytest
from cli_support import add_reference, new_library
from pyrefman_cli import __version__, main

from pyrefman import ReferenceManager


def test_version_needs_no_library(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("PYREFMAN_LIBRARY", raising=False)

    code = main(["--version"])

    captured = capsys.readouterr()
    assert code == 0
    assert __version__ in captured.out
    assert captured.err == ""


def test_module_entry_point_answers_version(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("PYREFMAN_LIBRARY", raising=False)
    monkeypatch.setattr(sys, "argv", ["pyrefman_cli", "--version"])

    with pytest.raises(SystemExit) as raised:
        runpy.run_module("pyrefman_cli.__main__", run_name="__main__")

    captured = capsys.readouterr()
    assert raised.value.code == 0
    assert __version__ in captured.out
    assert captured.err == ""


def test_library_comes_from_the_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")
    monkeypatch.setenv("PYREFMAN_LIBRARY", str(library))

    code = main(["find"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "smith2020  article-journal  On Widgets  2020\n"
    assert captured.err == ""


def test_library_option_wins_over_the_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")
    monkeypatch.setenv("PYREFMAN_LIBRARY", str(tmp_path / "missing"))

    code = main(["--library", str(library), "find"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "smith2020  article-journal  On Widgets  2020\n"
    assert captured.err == ""


def test_library_option_works_before_and_after_the_subcommand(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    before = main(["--library", str(library), "find"])
    before_output = capsys.readouterr()
    after = main(["find", "--library", str(library)])
    after_output = capsys.readouterr()

    assert before == 0
    assert after == 0
    assert before_output.out == after_output.out
    assert "smith2020" in before_output.out


def test_missing_library_exits_3_with_library_code(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("PYREFMAN_LIBRARY", raising=False)

    code = main(["find"])

    captured = capsys.readouterr()
    assert code == 3
    assert captured.out == ""
    assert "library" in captured.err.lower()
    assert "~/Library" in captured.err


def test_non_existent_library_exits_3_and_is_not_created(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "missing"

    code = main(["--library", str(target), "find"])

    captured = capsys.readouterr()
    assert code == 3
    assert not target.exists()
    assert str(target) in captured.err


def test_file_library_path_exits_3(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "not-a-library"
    path.write_text("not a directory", encoding="utf-8")

    code = main(["--library", str(path), "find"])

    captured = capsys.readouterr()
    assert code == 3
    assert captured.out == ""
    assert "not a directory" in captured.err


def test_empty_directory_is_a_valid_library(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)

    code = main(["--library", str(library), "find"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == ""
    assert captured.err == ""


def test_find_lists_every_reference_in_the_facade_order(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    add_reference(manager, "zed2020", title="Zeta")
    add_reference(manager, "abc2020", title="Alpha")

    code = main(["--library", str(library), "find"])

    captured = capsys.readouterr()
    assert code == 0
    keys = [line.split("  ", 1)[0] for line in captured.out.splitlines()]
    assert keys == ["abc2020", "zed2020"]
    assert captured.err == ""


def test_find_preserves_the_facade_order_for_a_query(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    add_reference(manager, "zed2020", title="Widgets")
    add_reference(manager, "abc2020", title="Widgets and Gadgets")

    code = main(["--library", str(library), "find", "widgets"])

    captured = capsys.readouterr()
    assert code == 0
    keys = [line.split("  ", 1)[0] for line in captured.out.splitlines()]
    assert keys == ["zed2020", "abc2020"]


def test_find_filters_by_the_query_language(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    add_reference(manager, "smith2020", title="Widgets", family="Smith")
    add_reference(manager, "doe2021", title="Gadgets", family="Doe")

    code = main(["--library", str(library), "find", "author:smith"])

    captured = capsys.readouterr()
    assert code == 0
    assert [line.split("  ", 1)[0] for line in captured.out.splitlines()] == ["smith2020"]


def test_find_text_line_names_key_type_title_and_year(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "find"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "smith2020  article-journal  On Widgets  2020\n"
    assert "\x1b" not in captured.out


def test_find_text_shortens_a_long_title(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    title = "A" * 100
    add_reference(ReferenceManager(library), "smith2020", title=title)

    code = main(["--library", str(library), "find"])

    captured = capsys.readouterr()
    assert code == 0
    shown = captured.out.splitlines()[0].split("  ")[2]
    assert len(shown) <= 60
    assert shown.endswith("...")


def test_find_without_matches_exits_0_and_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "find", "nomatch"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == ""
    assert captured.err == ""


def test_find_query_syntax_error_exits_2_as_usage(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)

    code = main(["--library", str(library), "find", "author:"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert "author" in captured.err


def test_show_prints_exactly_the_matching_key(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    add_reference(manager, "smith2020", title="On Widgets")
    add_reference(manager, "smith2020a", title="A Different Work")

    code = main(["--library", str(library), "show", "smith2020"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == (
        "key: smith2020\n"
        "type: article-journal\n"
        "fields:\n"
        '  author: [{"family": "Smith", "given": "Jane"}]\n'
        '  issued: {"date-parts": [[2020]]}\n'
        "  title: On Widgets\n"
        "collections: none\n"
        "attachments: none\n"
    )
    assert captured.err == ""


def test_show_text_lists_fields_collections_and_attachments(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    add_reference(
        manager,
        "smith2020",
        collections=["Reading list", "Science/Biology"],
    )
    source = tmp_path / "widgets.pdf"
    source.write_bytes(b"%PDF widgets")
    attachment = manager.attach("smith2020", source, origin="download")

    code = main(["--library", str(library), "show", "smith2020"])

    captured = capsys.readouterr()
    assert code == 0
    assert "title: On Widgets" in captured.out
    assert "collections: Reading list, Science/Biology" in captured.out
    assert f"path: {attachment.path}" in captured.out
    assert "origin: download" in captured.out
    assert "managed: true" in captured.out
    assert "\x1b" not in captured.out


def test_show_missing_key_exits_1_not_found(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["--library", str(library), "show", "missing"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert "missing" in captured.err


def test_show_ambiguous_key_exits_1_failed_and_lists_keys(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library, unique_keys=False)
    add_reference(manager, "dup", title="First")
    add_reference(manager, "dup", title="Second")
    manager.rename("dup", "other")

    code = main(["--library", str(library), "show", "dup"])

    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert "dup" in captured.err
    assert "other" in captured.err


def test_show_resolves_an_alias(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    add_reference(manager, "smith2020", title="On Widgets")
    manager.rename("smith2020", "smith2021")

    code = main(["--library", str(library), "show", "smith2020"])

    captured = capsys.readouterr()
    assert code == 0
    assert "key: smith2021" in captured.out
    assert "On Widgets" in captured.out


def test_no_command_is_a_usage_error(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    library = new_library(tmp_path)

    code = main(["--library", str(library)])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert captured.err != ""


def test_unknown_command_is_a_usage_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)

    code = main(["--library", str(library), "bogus"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert captured.err != ""
