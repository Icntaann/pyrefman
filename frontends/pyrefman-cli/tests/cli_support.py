"""Helpers the CLI tests share, so one layout change does not break several files."""

from __future__ import annotations

from pathlib import Path

from pyrefman import Reference, ReferenceManager


def new_library(tmp_path: Path) -> Path:
    """Create an empty directory to use as a library.

    Parameters
    ----------
    tmp_path : pathlib.Path
        The test's own directory.

    Returns
    -------
    pathlib.Path
        ``tmp_path / "library"``, created.
    """
    library = tmp_path / "library"
    library.mkdir()
    return library


def add_reference(
    manager: ReferenceManager,
    key: str,
    *,
    title: str = "On Widgets",
    family: str = "Smith",
    year: int = 2020,
    type: str = "article-journal",
    collections: list[str] | None = None,
) -> Reference:
    """Add one reference through the façade and return what it stored.

    Parameters
    ----------
    manager : ReferenceManager
        The library to add to.
    key : str
        The citation key to ask for.
    title : str, optional
        The title, ``"On Widgets"`` by default.
    family : str, optional
        The author's family name, ``"Smith"`` by default.
    year : int, optional
        The issued year, ``2020`` by default.
    type : str, optional
        The CSL type, ``"article-journal"`` by default.
    collections : list of str, optional
        The collections to file the reference in.

    Returns
    -------
    Reference
        The stored reference.
    """
    fields: dict[str, object] = {
        "title": title,
        "author": [{"family": family, "given": "Jane"}],
        "issued": {"date-parts": [[year]]},
    }
    stored = manager.add(fields, type=type, key=key, collections=collections)
    assert stored is not None
    return stored
