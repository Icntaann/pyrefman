"""Helpers the CLI tests share, so one layout change does not break several files."""

from __future__ import annotations

import os
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pyrefman_cli.cli as cli_module

from pyrefman import Reference, ReferenceManager
from pyrefman.core.importing import ImportedEntry, SourceReading, SourceRecord
from pyrefman.core.resolution import IdentifierKind
from pyrefman.plugins import Registry
from pyrefman.ports import Layout


def isolated_environment(tmp_path: Path) -> dict[str, str]:
    """Build a subprocess environment that cannot see the developer's configuration.

    Parameters
    ----------
    tmp_path : pathlib.Path
        The test's own directory, used as the isolated ``XDG_CONFIG_HOME`` and ``HOME``.

    Returns
    -------
    dict
        The current environment without the user configuration and library variables,
        with both configuration roots pointed below ``tmp_path``.
    """
    environment = {
        name: value
        for name, value in os.environ.items()
        if name not in ("XDG_CONFIG_HOME", "HOME", "PYREFMAN_CONFIG", "PYREFMAN_LIBRARY")
    }
    environment["XDG_CONFIG_HOME"] = str(tmp_path / "xdg")
    environment["HOME"] = str(tmp_path / "home")
    return environment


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


@dataclass
class StubResolver:
    """A resolver that answers with exactly what a test handed it."""

    name: str = "stub"
    schemes: tuple[str, ...] = ("doi",)
    fields: dict[str, Any] | None = None
    error: str | None = None
    seen: list[str] = field(default_factory=list)

    def resolve(self, identifier: str) -> tuple[dict[str, Any] | None, str | None]:
        self.seen.append(identifier)
        if self.error is not None:
            return None, self.error
        return self.fields, None


def stub_doi_kind() -> IdentifierKind:
    """An offline DOI identifier kind for tests that never touch the network."""
    pattern = re.compile(r"(?:doi:)?10\.\d{4,9}/\S+", re.IGNORECASE)

    def canonical(candidate: str) -> str:
        prefix, separator, rest = candidate.partition(":")
        return rest if separator and prefix.casefold() == "doi" else candidate

    return IdentifierKind(scheme="doi", patterns=(pattern,), validate=canonical)


@dataclass
class StubImporter:
    """An importer that reports what it was asked to read and returns fixed entries."""

    name: str
    extensions: tuple[str, ...]
    entries: list[ImportedEntry] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    loads: list[Path] = field(default_factory=list)

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        self.loads.append(Path(path))
        return list(self.entries), list(self.warnings)


@dataclass
class StubSource:
    """A Source that returns the reading a test prepared."""

    name: str
    records: list[SourceRecord] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    reads: int = 0

    def read(self) -> SourceReading:
        self.reads += 1
        return SourceReading(records=tuple(self.records), warnings=tuple(self.warnings))


def write_config(xdg_config_home: Path, content: str) -> Path:
    """Write ``pyrefman/config.toml`` under one XDG configuration directory.

    Parameters
    ----------
    xdg_config_home : pathlib.Path
        The configuration root, as ``XDG_CONFIG_HOME`` names it.
    content : str
        The TOML text to write.

    Returns
    -------
    pathlib.Path
        The configuration file created.
    """
    config = xdg_config_home / "pyrefman" / "config.toml"
    config.parent.mkdir(parents=True)
    config.write_text(content, encoding="utf-8")
    return config


def use_registry(monkeypatch: Any, registry: Registry) -> None:
    """Make the CLI open a real manager carrying a test's registry and no discovery."""

    def factory(library: Path, **kwargs: Any) -> ReferenceManager:
        return ReferenceManager(library, registry=registry, **kwargs)

    monkeypatch.setattr(cli_module, "ReferenceManager", factory)


def use_manager(
    monkeypatch: Any,
    *,
    key_pattern: str | None = None,
    layout: Callable[[Path], Layout] | None = None,
    repository: Callable[[Path], Any] | None = None,
) -> None:
    """Make the CLI open a real manager with a test's pattern, layout or repository.

    Each callable receives the library path the CLI opened and returns the collaborator
    for it; an omitted collaborator keeps the manager default.

    Parameters
    ----------
    monkeypatch : pytest.MonkeyPatch
        The test's monkeypatch fixture.
    key_pattern : str, optional
        The key pattern the manager uses when supplied.
    layout : callable, optional
        Builds the layout for the opened library.
    repository : callable, optional
        Builds the repository for the opened library.
    """

    def factory(library: Path, **kwargs: Any) -> ReferenceManager:
        overrides: dict[str, Any] = {}
        if key_pattern is not None:
            overrides["key_pattern"] = key_pattern
        if layout is not None:
            overrides["layout"] = layout(library)
        if repository is not None:
            overrides["repository"] = repository(library)
        return ReferenceManager(library, **{**kwargs, **overrides})

    monkeypatch.setattr(cli_module, "ReferenceManager", factory)
