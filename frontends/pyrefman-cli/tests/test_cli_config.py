"""The CLI reads the default XDG configuration file and takes its library from it."""

from __future__ import annotations

from pathlib import Path

import pytest
from cli_support import add_reference, new_library, write_config
from pyrefman_cli import main

from pyrefman import ReferenceManager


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
