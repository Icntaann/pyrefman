"""Isolate every CLI test from the developer's user configuration and library."""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def isolated_user_configuration(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Point configuration and library environment variables inside the test's directory."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("PYREFMAN_CONFIG", raising=False)
    monkeypatch.delenv("PYREFMAN_LIBRARY", raising=False)
