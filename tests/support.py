"""Helpers the tests share, so one change to the layout does not break four files."""

from __future__ import annotations

from pathlib import Path

import yaml

from pyrefman.adapters import RECORD_NAME

WIDGETS = {
    "title": "On Widgets",
    "author": [{"family": "Smith", "given": "Jane"}],
    "issued": {"date-parts": [[2020]]},
}


def record_of(root: Path, key: str) -> Path:
    """Find a record by the key inside it — directories are named by identity now."""
    for path in root.rglob(RECORD_NAME):
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
        if document.get("citation-key") == key:
            return path
    raise AssertionError(f"no record for {key}")


def paper(tmp_path: Path, name: str = "widgets.pdf", body: bytes = b"%PDF widgets") -> Path:
    path = tmp_path / name
    path.write_bytes(body)
    return path
