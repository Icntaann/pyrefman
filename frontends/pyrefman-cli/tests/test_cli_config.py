"""The CLI reads the default XDG configuration file and takes its library from it."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from cli_support import add_reference, new_library, write_config
from pyrefman_cli import __version__, main

from pyrefman import ReferenceManager


def _configured_library(tmp_path: Path, name: str = "library") -> Path:
    library = tmp_path / name
    library.mkdir()
    return library


def test_default_xdg_config_supplies_the_library(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")
    write_config(tmp_path / "xdg", f'library = "{library}"\n')

    code = main(["find"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "smith2020  article-journal  On Widgets  2020\n"
    assert captured.err == ""


def test_home_fallback_config_supplies_the_library_when_xdg_is_unset(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    write_config(tmp_path / "home" / ".config", f'library = "{library}"\n')

    code = main(["find"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "smith2020  article-journal  On Widgets  2020\n"
    assert captured.err == ""


def test_home_fallback_config_supplies_the_library_when_xdg_is_empty(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")
    monkeypatch.setenv("XDG_CONFIG_HOME", "")
    write_config(tmp_path / "home" / ".config", f'library = "{library}"\n')

    code = main(["find"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "smith2020  article-journal  On Widgets  2020\n"
    assert captured.err == ""


def test_config_under_home_is_ignored_when_xdg_is_set(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    home_library = _configured_library(tmp_path, "home-library")
    add_reference(ReferenceManager(home_library), "home2020")
    xdg_library = _configured_library(tmp_path, "xdg-library")
    add_reference(ReferenceManager(xdg_library), "xdg2020")
    write_config(tmp_path / "home" / ".config", f'library = "{home_library}"\n')
    write_config(tmp_path / "xdg", f'library = "{xdg_library}"\n')

    code = main(["find"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "xdg2020  article-journal  On Widgets  2020\n"
    assert captured.err == ""


def test_missing_default_config_is_not_an_error_and_creates_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")
    xdg = tmp_path / "xdg"

    code = main(["--library", str(library), "find"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "smith2020  article-journal  On Widgets  2020\n"
    assert captured.err == ""
    assert not xdg.exists()


def test_missing_default_config_and_missing_default_library_exits_3(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(["find"])

    captured = capsys.readouterr()
    assert code == 3
    assert captured.out == ""
    assert "library" in captured.err.lower()
    assert "~/Library" in captured.err
    assert not (tmp_path / "xdg").exists()
    assert not (tmp_path / "home" / "Library").exists()


def test_default_library_is_used_when_nothing_names_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = tmp_path / "home" / "Library"
    library.mkdir(parents=True)
    add_reference(ReferenceManager(library), "smith2020")

    code = main(["find"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "smith2020  article-journal  On Widgets  2020\n"
    assert captured.err == ""


def test_library_option_wins_over_environment_and_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    flag_library = _configured_library(tmp_path, "flag-library")
    add_reference(ReferenceManager(flag_library), "flag2020")
    environment_library = _configured_library(tmp_path, "environment-library")
    add_reference(ReferenceManager(environment_library), "environment2020")
    configured_library = _configured_library(tmp_path, "configured-library")
    add_reference(ReferenceManager(configured_library), "configured2020")
    write_config(tmp_path / "xdg", f'library = "{configured_library}"\n')
    monkeypatch.setenv("PYREFMAN_LIBRARY", str(environment_library))

    assert _found_keys(capsys, "--library", str(flag_library)) == ["flag2020"]


def test_empty_library_option_exits_3_without_falling_back_to_config(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    configured_library = _configured_library(tmp_path, "configured-library")
    add_reference(ReferenceManager(configured_library), "configured2020")
    write_config(tmp_path / "xdg", f'library = "{configured_library}"\n')

    code = main(["--library", "", "find"])

    captured = capsys.readouterr()
    assert code == 3
    assert captured.out == ""
    assert captured.err.startswith("error:")
    assert "--library" in captured.err
    assert "library" in captured.err.lower()


def test_environment_wins_over_configured_library(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    environment_library = _configured_library(tmp_path, "environment-library")
    add_reference(ReferenceManager(environment_library), "environment2020")
    configured_library = _configured_library(tmp_path, "configured-library")
    add_reference(ReferenceManager(configured_library), "configured2020")
    write_config(tmp_path / "xdg", f'library = "{configured_library}"\n')
    monkeypatch.setenv("PYREFMAN_LIBRARY", str(environment_library))

    assert _found_keys(capsys) == ["environment2020"]


def test_empty_pyrefman_library_falls_through_to_the_configured_library(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    configured_library = _configured_library(tmp_path, "configured-library")
    add_reference(ReferenceManager(configured_library), "configured2020")
    write_config(tmp_path / "xdg", f'library = "{configured_library}"\n')
    monkeypatch.setenv("PYREFMAN_LIBRARY", "")

    assert _found_keys(capsys) == ["configured2020"]


def test_empty_config_file_is_accepted_and_creates_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")
    config = write_config(tmp_path / "xdg", "")

    code = main(["--library", str(library), "find"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "smith2020  article-journal  On Widgets  2020\n"
    assert captured.err == ""
    assert config.read_text(encoding="utf-8") == ""


def test_empty_config_file_without_a_library_exits_3(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_config(tmp_path / "xdg", "")

    code = main(["find"])

    captured = capsys.readouterr()
    assert code == 3
    assert captured.out == ""
    assert "library" in captured.err.lower()
    assert "~/Library" in captured.err


def test_empty_config_file_uses_the_default_library(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = tmp_path / "home" / "Library"
    library.mkdir(parents=True)
    add_reference(ReferenceManager(library), "smith2020")
    write_config(tmp_path / "xdg", "")

    code = main(["find"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "smith2020  article-journal  On Widgets  2020\n"
    assert captured.err == ""


def test_configured_library_expands_tilde(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = tmp_path / "home" / "Library"
    library.mkdir(parents=True)
    add_reference(ReferenceManager(library), "smith2020")
    write_config(tmp_path / "xdg", 'library = "~/Library"\n')

    code = main(["find"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "smith2020  article-journal  On Widgets  2020\n"
    assert captured.err == ""


def test_configured_library_resolves_a_relative_path_against_the_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = tmp_path / "relative-library"
    library.mkdir()
    add_reference(ReferenceManager(library), "smith2020")
    write_config(tmp_path / "xdg", 'library = "relative-library"\n')
    monkeypatch.chdir(tmp_path)

    code = main(["find"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "smith2020  article-journal  On Widgets  2020\n"
    assert captured.err == ""


def test_configured_library_missing_path_exits_3_and_is_not_created(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = tmp_path / "nested" / "missing-library"
    write_config(tmp_path / "xdg", f'library = "{missing}"\n')

    code = main(["find"])

    captured = capsys.readouterr()
    assert code == 3
    assert captured.out == ""
    assert "library" in captured.err.lower()
    assert not missing.exists()
    assert not (tmp_path / "nested").exists()


def test_configured_library_file_path_exits_3(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    not_a_directory = tmp_path / "not-a-directory"
    not_a_directory.write_text("not a directory", encoding="utf-8")
    write_config(tmp_path / "xdg", f'library = "{not_a_directory}"\n')

    code = main(["find"])

    captured = capsys.readouterr()
    assert code == 3
    assert captured.out == ""
    assert "not a directory" in captured.err


def _add_colliding_references(capsys: pytest.CaptureFixture[str], *prefix: str) -> tuple[int, int]:
    """Add two references with the same explicit key through the CLI."""
    first = main([*prefix, "add", "--title", "First", "--year", "2020", "--key", "dup"])
    capsys.readouterr()
    second = main([*prefix, "add", "--title", "Second", "--year", "2021", "--key", "dup"])
    capsys.readouterr()
    return first, second


def _found_keys(capsys: pytest.CaptureFixture[str], *prefix: str) -> list[str]:
    """Run ``find`` and return the citation key at the start of each output line."""
    found = main([*prefix, "find"])
    captured = capsys.readouterr()
    assert found == 0
    return [line.split("  ", 1)[0] for line in captured.out.splitlines()]


def test_configured_unique_keys_false_keeps_a_colliding_explicit_key(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    write_config(tmp_path / "xdg", f'library = "{library}"\nunique_keys = false\n')

    first, second = _add_colliding_references(capsys)

    assert first == 0
    assert second == 0
    assert _found_keys(capsys) == ["dup", "dup"]


def test_configured_unique_keys_true_renames_a_colliding_explicit_key(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    write_config(tmp_path / "xdg", f'library = "{library}"\nunique_keys = true\n')

    first, second = _add_colliding_references(capsys)

    assert first == 0
    assert second == 0
    assert _found_keys(capsys) == ["dup", "dupa"]


def test_absent_unique_keys_renames_a_colliding_explicit_key(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    write_config(tmp_path / "xdg", f'library = "{library}"\n')

    first, second = _add_colliding_references(capsys)

    assert first == 0
    assert second == 0
    assert _found_keys(capsys) == ["dup", "dupa"]


def test_unique_keys_false_applies_when_the_library_flag_supplies_the_path(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    write_config(tmp_path / "xdg", "unique_keys = false\n")
    prefix = ["--library", str(library)]

    first, second = _add_colliding_references(capsys, *prefix)

    assert first == 0
    assert second == 0
    assert _found_keys(capsys, *prefix) == ["dup", "dup"]


def test_unique_keys_false_applies_when_pyrefman_library_supplies_the_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    monkeypatch.setenv("PYREFMAN_LIBRARY", str(library))
    write_config(tmp_path / "xdg", "unique_keys = false\n")

    first, second = _add_colliding_references(capsys)

    assert first == 0
    assert second == 0
    assert _found_keys(capsys) == ["dup", "dup"]


def test_unique_keys_false_in_an_explicit_config_file_keeps_the_key(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    config = tmp_path / "project.toml"
    config.write_text("unique_keys = false\n", encoding="utf-8")
    prefix = ["--config", str(config), "--library", str(library)]

    first, second = _add_colliding_references(capsys, *prefix)

    assert first == 0
    assert second == 0
    assert _found_keys(capsys, *prefix) == ["dup", "dup"]


def test_no_config_leaves_unique_keys_enabled(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    write_config(tmp_path / "xdg", f'library = "{library}"\nunique_keys = false\n')
    prefix = ["--no-config", "--library", str(library)]

    first, second = _add_colliding_references(capsys, *prefix)

    assert first == 0
    assert second == 0
    assert _found_keys(capsys, "--library", str(library)) == ["dup", "dupa"]


def test_no_config_ignores_unique_keys_in_pyrefman_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    config = tmp_path / "project.toml"
    config.write_text("unique_keys = false\n", encoding="utf-8")
    monkeypatch.setenv("PYREFMAN_CONFIG", str(config))
    prefix = ["--no-config", "--library", str(library)]

    first, second = _add_colliding_references(capsys, *prefix)

    assert first == 0
    assert second == 0
    assert _found_keys(capsys, "--library", str(library)) == ["dup", "dupa"]


@pytest.mark.parametrize(
    "content",
    [
        'unique_keys = "false"\n',
        "unique_keys = 0\n",
        "unique_keys = 1\n",
        "unique_keys = 2.5\n",
        'unique_keys = ["false"]\n',
        "[unique_keys]\nvalue = false\n",
    ],
)
def test_wrong_unique_keys_type_exits_2_usage_naming_file_and_key(
    tmp_path: Path, content: str, capsys: pytest.CaptureFixture[str]
) -> None:
    config = write_config(tmp_path / "xdg", content)

    code = main(["find"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert captured.err.startswith("error:")
    assert str(config) in captured.err
    assert "unique_keys" in captured.err
    assert "boolean" in captured.err


def test_wrong_unique_keys_type_with_json_is_a_usage_json_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = write_config(tmp_path / "xdg", 'unique_keys = "false"\n')

    code = main(["--json", "find"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    lines = captured.err.splitlines()
    assert len(lines) == 1
    payload = json.loads(lines[0])
    assert payload["error"]["code"] == "usage"
    assert str(config) in payload["error"]["message"]
    assert "unique_keys" in payload["error"]["message"]


def test_unique_keys_has_no_cli_flag(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    library = new_library(tmp_path)

    code = main(
        [
            "--library",
            str(library),
            "add",
            "--title",
            "First",
            "--unique-keys",
            "false",
        ]
    )

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert "--unique-keys" in captured.err
    assert ReferenceManager(library).find("") == []


def test_environment_cannot_override_unique_keys(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    monkeypatch.setenv("PYREFMAN_UNIQUE_KEYS", "false")
    write_config(tmp_path / "xdg", f'library = "{library}"\n')

    first, second = _add_colliding_references(capsys)

    assert first == 0
    assert second == 0
    assert _found_keys(capsys) == ["dup", "dupa"]


def test_unknown_key_exits_2_usage_naming_file_and_key(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = write_config(tmp_path / "xdg", 'bogus = "value"\n')

    code = main(["find"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert str(config) in captured.err
    assert "bogus" in captured.err


@pytest.mark.parametrize(
    "content",
    [
        "library = 42\n",
        "library = true\n",
        'library = ["a"]\n',
        '[library]\npath = "x"\n',
    ],
)
def test_wrong_library_type_exits_2_usage_naming_file_and_key(
    tmp_path: Path, content: str, capsys: pytest.CaptureFixture[str]
) -> None:
    config = write_config(tmp_path / "xdg", content)

    code = main(["find"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert str(config) in captured.err
    assert "library" in captured.err


def test_empty_library_value_exits_2_usage_naming_file_and_key(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = write_config(tmp_path / "xdg", 'library = ""\n')

    code = main(["find"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert str(config) in captured.err
    assert "library" in captured.err
    assert "empty" in captured.err


def test_malformed_config_exits_2_usage_naming_file_and_reason(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = write_config(tmp_path / "xdg", "library = [\n")

    code = main(["find"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert captured.err.startswith("error:")
    assert str(config) in captured.err
    assert "parse" in captured.err.lower()


def test_unreadable_config_exits_2_usage_naming_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = tmp_path / "xdg" / "pyrefman" / "config.toml"
    config.mkdir(parents=True)

    code = main(["find"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert str(config) in captured.err
    assert "read" in captured.err.lower()


@pytest.mark.skipif(os.geteuid() == 0, reason="permission bits do not apply to root")
def test_permission_denied_default_config_exits_2_usage_naming_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = write_config(tmp_path / "xdg", f'library = "{tmp_path}"\n')
    mode = config.stat().st_mode & 0o777
    config.chmod(0o000)
    try:
        code = main(["find"])
    finally:
        config.chmod(mode)

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert str(config) in captured.err
    assert "read" in captured.err.lower()


def test_config_error_with_json_is_a_json_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = write_config(tmp_path / "xdg", 'bogus = "value"\n')

    code = main(["--json", "find"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    lines = captured.err.splitlines()
    assert len(lines) == 1
    payload = json.loads(lines[0])
    assert payload["error"]["code"] == "usage"
    assert str(config) in payload["error"]["message"]
    assert "bogus" in payload["error"]["message"]


def test_malformed_config_is_read_when_the_flag_supplies_the_library(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    config = write_config(tmp_path / "xdg", "library = [\n")

    code = main(["--library", str(library), "find"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert str(config) in captured.err


def test_malformed_config_is_read_when_the_environment_supplies_the_library(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    monkeypatch.setenv("PYREFMAN_LIBRARY", str(library))
    config = write_config(tmp_path / "xdg", "library = [\n")

    code = main(["find"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert str(config) in captured.err


def test_version_ignores_a_malformed_default_config(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_config(tmp_path / "xdg", "library = [\n")

    code = main(["--version"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == f"pyrefman {__version__}\n"
    assert captured.err == ""


def test_help_ignores_a_malformed_default_config(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_config(tmp_path / "xdg", "library = [\n")

    code = main(["--help"])

    captured = capsys.readouterr()
    assert code == 0
    assert "usage: pyrefman" in captured.out
    assert captured.err == ""


def test_config_option_supplies_the_file_before_the_subcommand(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")
    config = tmp_path / "project.toml"
    config.write_text(f'library = "{library}"\n', encoding="utf-8")

    code = main(["--config", str(config), "find"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "smith2020  article-journal  On Widgets  2020\n"
    assert captured.err == ""


def test_config_option_supplies_the_file_after_the_subcommand(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")
    config = tmp_path / "project.toml"
    config.write_text(f'library = "{library}"\n', encoding="utf-8")

    code = main(["find", "--config", str(config)])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "smith2020  article-journal  On Widgets  2020\n"
    assert captured.err == ""


def test_pyrefman_config_supplies_the_file_when_the_flag_is_absent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")
    config = tmp_path / "project.toml"
    config.write_text(f'library = "{library}"\n', encoding="utf-8")
    monkeypatch.setenv("PYREFMAN_CONFIG", str(config))

    code = main(["find"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "smith2020  article-journal  On Widgets  2020\n"
    assert captured.err == ""


def test_config_option_wins_over_pyrefman_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    flag_library = _configured_library(tmp_path, "flag-library")
    add_reference(ReferenceManager(flag_library), "flag2020")
    environment_library = _configured_library(tmp_path, "environment-library")
    add_reference(ReferenceManager(environment_library), "environment2020")
    flag_config = tmp_path / "flag.toml"
    flag_config.write_text(f'library = "{flag_library}"\n', encoding="utf-8")
    environment_config = tmp_path / "environment.toml"
    environment_config.write_text(f'library = "{environment_library}"\n', encoding="utf-8")
    monkeypatch.setenv("PYREFMAN_CONFIG", str(environment_config))

    assert _found_keys(capsys, "--config", str(flag_config)) == ["flag2020"]


def test_pyrefman_config_wins_over_the_default_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    default_library = _configured_library(tmp_path, "default-library")
    add_reference(ReferenceManager(default_library), "default2020")
    environment_library = _configured_library(tmp_path, "environment-library")
    add_reference(ReferenceManager(environment_library), "environment2020")
    write_config(tmp_path / "xdg", f'library = "{default_library}"\n')
    environment_config = tmp_path / "environment.toml"
    environment_config.write_text(f'library = "{environment_library}"\n', encoding="utf-8")
    monkeypatch.setenv("PYREFMAN_CONFIG", str(environment_config))

    assert _found_keys(capsys) == ["environment2020"]


def test_config_option_wins_over_the_default_config(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    default_library = _configured_library(tmp_path, "default-library")
    add_reference(ReferenceManager(default_library), "default2020")
    flag_library = _configured_library(tmp_path, "flag-library")
    add_reference(ReferenceManager(flag_library), "flag2020")
    write_config(tmp_path / "xdg", f'library = "{default_library}"\n')
    flag_config = tmp_path / "flag.toml"
    flag_config.write_text(f'library = "{flag_library}"\n', encoding="utf-8")

    assert _found_keys(capsys, "--config", str(flag_config)) == ["flag2020"]


def test_empty_pyrefman_config_is_treated_as_unset(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = _configured_library(tmp_path, "default-library")
    add_reference(ReferenceManager(library), "default2020")
    write_config(tmp_path / "xdg", f'library = "{library}"\n')
    monkeypatch.setenv("PYREFMAN_CONFIG", "")

    assert _found_keys(capsys) == ["default2020"]


def test_config_option_expands_tilde(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    library = _configured_library(tmp_path, "home-library")
    add_reference(ReferenceManager(library), "smith2020")
    home = tmp_path / "home"
    home.mkdir(parents=True)
    (home / "config.toml").write_text(f'library = "{library}"\n', encoding="utf-8")

    code = main(["--config", "~/config.toml", "find"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "smith2020  article-journal  On Widgets  2020\n"
    assert captured.err == ""


def test_pyrefman_config_expands_tilde(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = _configured_library(tmp_path, "home-library")
    add_reference(ReferenceManager(library), "smith2020")
    home = tmp_path / "home"
    home.mkdir(parents=True)
    (home / "config.toml").write_text(f'library = "{library}"\n', encoding="utf-8")
    monkeypatch.setenv("PYREFMAN_CONFIG", "~/config.toml")

    code = main(["find"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "smith2020  article-journal  On Widgets  2020\n"
    assert captured.err == ""


def test_config_option_resolves_a_relative_path_against_the_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")
    work = tmp_path / "work"
    work.mkdir()
    (work / "refman.toml").write_text(f'library = "{library}"\n', encoding="utf-8")
    monkeypatch.chdir(work)

    code = main(["--config", "refman.toml", "find"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "smith2020  article-journal  On Widgets  2020\n"
    assert captured.err == ""


def test_pyrefman_config_resolves_a_relative_path_against_the_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")
    work = tmp_path / "work"
    work.mkdir()
    (work / "refman.toml").write_text(f'library = "{library}"\n', encoding="utf-8")
    monkeypatch.chdir(work)
    monkeypatch.setenv("PYREFMAN_CONFIG", "refman.toml")

    code = main(["find"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "smith2020  article-journal  On Widgets  2020\n"
    assert captured.err == ""


def test_missing_config_option_file_exits_2_usage_naming_path_and_reason(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = tmp_path / "missing.toml"

    code = main(["--config", str(missing), "find"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert captured.err.startswith("error:")
    assert str(missing) in captured.err
    assert "does not exist" in captured.err.lower()


def test_missing_pyrefman_config_file_exits_2_usage_naming_path_and_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = tmp_path / "missing.toml"
    monkeypatch.setenv("PYREFMAN_CONFIG", str(missing))

    code = main(["find"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert str(missing) in captured.err
    assert "does not exist" in captured.err.lower()


def test_unreadable_config_option_file_exits_2_usage_naming_path(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    unreadable = tmp_path / "config-directory"
    unreadable.mkdir()

    code = main(["--config", str(unreadable), "find"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert str(unreadable) in captured.err
    assert "read" in captured.err.lower()


@pytest.mark.skipif(os.geteuid() == 0, reason="permission bits do not apply to root")
def test_permission_denied_config_option_file_exits_2_usage_naming_path(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = tmp_path / "project.toml"
    config.write_text(f'library = "{tmp_path}"\n', encoding="utf-8")
    mode = config.stat().st_mode & 0o777
    config.chmod(0o000)
    try:
        code = main(["--config", str(config), "find"])
    finally:
        config.chmod(mode)

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert str(config) in captured.err
    assert "read" in captured.err.lower()


def test_malformed_config_option_file_exits_2_usage_naming_path_and_reason(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = tmp_path / "project.toml"
    config.write_text("library = [\n", encoding="utf-8")

    code = main(["--config", str(config), "find"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert captured.err.startswith("error:")
    assert str(config) in captured.err
    assert "parse" in captured.err.lower()


def test_malformed_pyrefman_config_file_exits_2_usage_naming_path_and_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    config = tmp_path / "project.toml"
    config.write_text("library = [\n", encoding="utf-8")
    monkeypatch.setenv("PYREFMAN_CONFIG", str(config))

    code = main(["find"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert str(config) in captured.err
    assert "parse" in captured.err.lower()


def test_explicit_config_file_rejects_unknown_keys(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = tmp_path / "project.toml"
    config.write_text('bogus = "value"\n', encoding="utf-8")

    code = main(["--config", str(config), "find"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert str(config) in captured.err
    assert "bogus" in captured.err


def test_explicit_config_file_rejects_an_empty_library(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = tmp_path / "project.toml"
    config.write_text('library = ""\n', encoding="utf-8")

    code = main(["--config", str(config), "find"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert str(config) in captured.err
    assert "library" in captured.err
    assert "empty" in captured.err


def test_explicit_config_file_rejects_a_wrong_library_type(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = tmp_path / "project.toml"
    config.write_text("library = 42\n", encoding="utf-8")

    code = main(["--config", str(config), "find"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert str(config) in captured.err
    assert "library" in captured.err


def test_configured_library_in_an_explicit_file_loses_to_the_library_flag(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    flag_library = _configured_library(tmp_path, "flag-library")
    add_reference(ReferenceManager(flag_library), "flag2020")
    configured_library = _configured_library(tmp_path, "configured-library")
    add_reference(ReferenceManager(configured_library), "configured2020")
    config = tmp_path / "project.toml"
    config.write_text(f'library = "{configured_library}"\n', encoding="utf-8")

    assert _found_keys(capsys, "--library", str(flag_library), "--config", str(config)) == [
        "flag2020"
    ]


def test_configured_library_in_an_explicit_file_loses_to_pyrefman_library(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    environment_library = _configured_library(tmp_path, "environment-library")
    add_reference(ReferenceManager(environment_library), "environment2020")
    configured_library = _configured_library(tmp_path, "configured-library")
    add_reference(ReferenceManager(configured_library), "configured2020")
    config = tmp_path / "project.toml"
    config.write_text(f'library = "{configured_library}"\n', encoding="utf-8")
    monkeypatch.setenv("PYREFMAN_LIBRARY", str(environment_library))

    assert _found_keys(capsys, "--config", str(config)) == ["environment2020"]


def test_configured_library_in_an_explicit_file_missing_exits_3_and_is_not_created(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = tmp_path / "nested" / "missing-library"
    config = tmp_path / "project.toml"
    config.write_text(f'library = "{missing}"\n', encoding="utf-8")

    code = main(["--config", str(config), "find"])

    captured = capsys.readouterr()
    assert code == 3
    assert captured.out == ""
    assert "library" in captured.err.lower()
    assert not missing.exists()
    assert not (tmp_path / "nested").exists()


def test_explicit_config_error_with_json_is_a_json_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = tmp_path / "project.toml"
    config.write_text("library = [\n", encoding="utf-8")

    code = main(["--config", str(config), "--json", "find"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    lines = captured.err.splitlines()
    assert len(lines) == 1
    payload = json.loads(lines[0])
    assert payload["error"]["code"] == "usage"
    assert str(config) in payload["error"]["message"]


def test_config_option_with_empty_value_exits_2_usage(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(["--config", "", "find"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert captured.err.startswith("error:")
    assert "config" in captured.err.lower()
    assert "empty" in captured.err.lower()


def test_no_config_ignores_the_default_config_file_before_the_subcommand(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")
    write_config(tmp_path / "xdg", "library = [\n")

    code = main(["--no-config", "--library", str(library), "find"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "smith2020  article-journal  On Widgets  2020\n"
    assert captured.err == ""


def test_no_config_ignores_the_default_config_file_after_the_subcommand(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    add_reference(ReferenceManager(library), "smith2020")
    write_config(tmp_path / "xdg", "library = [\n")

    code = main(["find", "--no-config", "--library", str(library)])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "smith2020  article-journal  On Widgets  2020\n"
    assert captured.err == ""


def test_no_config_ignores_pyrefman_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    config = tmp_path / "broken.toml"
    config.write_text("library = [\n", encoding="utf-8")
    monkeypatch.setenv("PYREFMAN_CONFIG", str(config))

    code = main(["--no-config", "find"])

    captured = capsys.readouterr()
    assert code == 3
    assert captured.out == ""
    assert "library" in captured.err.lower()
    assert "~/Library" in captured.err


def test_no_config_falls_back_to_the_default_library(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    configured_library = _configured_library(tmp_path, "configured-library")
    add_reference(ReferenceManager(configured_library), "configured2020")
    default_library = tmp_path / "home" / "Library"
    default_library.mkdir(parents=True)
    add_reference(ReferenceManager(default_library), "home2020")
    write_config(tmp_path / "xdg", f'library = "{configured_library}"\n')

    code = main(["--no-config", "find"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == "home2020  article-journal  On Widgets  2020\n"
    assert captured.err == ""


def test_no_config_with_config_exits_2_with_usage(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    config = tmp_path / "project.toml"
    config.write_text(f'library = "{library}"\n', encoding="utf-8")

    code = main(["--no-config", "--config", str(config), "find"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert captured.err.startswith("error:")
    assert "no-config" in captured.err
    assert "--config" in captured.err


def test_a_config_value_resembling_the_json_flag_does_not_select_json_errors(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = main(["--config", "--json", "find"])

    captured = capsys.readouterr()
    assert code == 2
    assert captured.out == ""
    assert captured.err.startswith("error:")


def test_version_ignores_an_explicit_malformed_config(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = tmp_path / "broken.toml"
    config.write_text("library = [\n", encoding="utf-8")

    code = main(["--config", str(config), "--version"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == f"pyrefman {__version__}\n"
    assert captured.err == ""
