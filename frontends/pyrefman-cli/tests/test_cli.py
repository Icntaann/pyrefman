"""The command line answers ``--version`` without a library to open."""

from __future__ import annotations

import runpy
import sys

import pytest
from pyrefman_cli import __version__, main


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
