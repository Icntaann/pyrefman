"""The command line's update command."""

from __future__ import annotations

from pathlib import Path

import pytest
from cli_support import add_reference, new_library
from pyrefman_cli import main

from pyrefman import ReferenceManager


def test_update_title_patches_only_the_title_and_prints_reference_then_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)
    manager = ReferenceManager(library)
    add_reference(manager, "smith2020")

    code = main(["--library", str(library), "update", "smith2020", "--title", "On Gadgets"])

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    assert captured.out.startswith("key: smith2020\ntype: article-journal\n")
    assert "title: On Gadgets" in captured.out
    assert "moved: 0\nmoves:\n  (none)\nrenames:\n  (none)\n" in captured.out
    reference = ReferenceManager(library).find("")[0]
    assert reference.fields == {
        "title": "On Gadgets",
        "author": [{"family": "Smith", "given": "Jane"}],
        "issued": {"date-parts": [[2020]]},
    }
    assert reference.type == "article-journal"
