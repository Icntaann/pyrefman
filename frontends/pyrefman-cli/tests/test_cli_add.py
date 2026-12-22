"""The command line's add command."""

from __future__ import annotations

from pathlib import Path

import pytest
from cli_support import new_library
from pyrefman_cli import main

from pyrefman import ReferenceManager


def test_add_creates_a_reference_from_the_sugar_flags(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    library = new_library(tmp_path)

    code = main(
        [
            "--library",
            str(library),
            "add",
            "--title",
            "On Widgets",
            "--author",
            "Smith, Jane",
            "--year",
            "2020",
            "--type",
            "article-journal",
            "--key",
            "smith2020",
        ]
    )

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    references = ReferenceManager(library).find("")
    assert [reference.citation_key for reference in references] == ["smith2020"]
    reference = references[0]
    assert reference.type == "article-journal"
    assert reference.fields == {
        "title": "On Widgets",
        "author": [{"family": "Smith", "given": "Jane"}],
        "issued": {"date-parts": [[2020]]},
    }
