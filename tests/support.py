"""Helpers the tests share, so one change to the layout does not break four files."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from pyrefman import Reference, ReferenceManager
from pyrefman.adapters import RECORD_NAME, DefaultLayout, DirectoryRepository
from pyrefman.core.importing import ImportedEntry
from pyrefman.core.resolution import IdentifierKind
from pyrefman.core.selection import Signature
from pyrefman.plugins import Registry
from pyrefman.ports import Layout
from pyrefman.use_cases.context import LibraryContext

WIDGETS = {
    "title": "On Widgets",
    "author": [{"family": "Smith", "given": "Jane"}],
    "issued": {"date-parts": [[2020]]},
}

#: How a stub kind spells each scheme. These are the shapes the owning packages provide,
#: restated here so a core test needs no installed plugin.
SHAPES = {
    "doi": r"(?:doi:)?10\.\d{4,9}/\S+",
    "arxiv": r"(?:arxiv:)?\d{4}\.\d{4,5}(?:v\d+)?",
    "isbn": r"(?:isbn[\s:]*)?(?:97[89][\s-]?)?(?:[\dXx][\s-]?){9}[\dXx]",
}


def library(tmp_path: Path) -> ReferenceManager:
    """A library under ``tmp_path`` with no plugins installed.

    The registry is empty, so nothing is discovered and nothing warns: a test that runs
    through the façade names exactly the plugins it uses.

    Parameters
    ----------
    tmp_path : pathlib.Path
        The test's own directory. The library root is ``tmp_path / "library"``.

    Returns
    -------
    ReferenceManager
        A manager over that root, with an empty registry.
    """
    return ReferenceManager(tmp_path / "library", registry=Registry())


def keys(found: list[Reference]) -> list[str]:
    """The citation keys of the references a test found, in the order it got them.

    Parameters
    ----------
    found : list of Reference
        What ``find`` returned.

    Returns
    -------
    list of str
        One citation key per reference.
    """
    return [reference.citation_key for reference in found]


def stub_kind(scheme: str) -> IdentifierKind:
    """A kind for one scheme, built the way its owning package would build it.

    Parameters
    ----------
    scheme : str
        One of :data:`SHAPES`; the kind owns that scheme and no other.

    Returns
    -------
    IdentifierKind
        A kind whose pattern is this suite's spelling of that scheme and whose
        canonical form drops the ``scheme:`` prefix.
    """
    pattern = re.compile(SHAPES[scheme], re.IGNORECASE)

    def canonical(candidate: str) -> str:
        prefix, separator, rest = candidate.partition(":")
        return rest if separator and prefix.casefold() == scheme else candidate

    return IdentifierKind(scheme=scheme, patterns=(pattern,), validate=canonical)


def record_of(root: Path, key: str) -> Path:
    """Find a record by the key inside it; directories carry identity, author and year."""
    for path in root.rglob(RECORD_NAME):
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
        if document.get("citation-key") == key:
            return path
    raise AssertionError(f"no record for {key}")


def paper(tmp_path: Path, name: str = "widgets.pdf", body: bytes = b"%PDF widgets") -> Path:
    path = tmp_path / name
    path.write_bytes(body)
    return path


def write(tmp_path: Path, name: str, body: str) -> Path:
    path = tmp_path / name
    path.write_text(body, encoding="utf-8")
    return path


def manager_with(tmp_path: Path, *importers: object) -> ReferenceManager:
    registry = Registry()
    for importer in importers:
        registry.register("importers", importer)
    return ReferenceManager(tmp_path / "library", registry=registry)


def context_at(
    root: Path, registry: Registry | None = None, layout: Layout | None = None
) -> LibraryContext:
    """The context a use-case collaborator reads, built without the façade.

    A collaborator's own contract is the subject of its test module, so the test
    constructs the collaborator with this context rather than through
    ``ReferenceManager``. Everything a manager would set up is here: the default key
    pattern, a directory store over the same root and the lookups.

    Parameters
    ----------
    root : pathlib.Path
        The library root. Nothing is written until a test stores a record.
    registry : Registry, optional
        The plugins the collaborator may reach. An empty registry by default, so a test
        names exactly what is installed.
    layout : Layout, optional
        The layout in force. :class:`DefaultLayout` over ``root`` by default; a second
        context over the same root with another layout is how a test drifts a library.

    Returns
    -------
    LibraryContext
        The live state, with its duplication index built from the store.
    """
    chosen = layout if layout is not None else DefaultLayout(root)
    context = LibraryContext(
        layout=chosen,
        key_pattern="{family}{year}",
        unique_keys=True,
        registry=registry if registry is not None else Registry(),
        importers=None,
        repository=DirectoryRepository(chosen),
    )
    context.rebuild_lookups()
    return context


@dataclass
class FakeEntryPoint:
    """One entry point, answering without an installed distribution.

    Attributes
    ----------
    name : str
        The entry point's name, as the group would list it.
    factory : callable or None
        What ``load()`` returns; discovery calls it to get the plugin.
    error : Exception or None
        Raised by ``load()`` instead, standing in for a broken package.
    """

    name: str
    factory: Callable[[], object] | None = None
    error: Exception | None = None

    def load(self) -> Callable[[], object] | None:
        if self.error is not None:
            raise self.error
        return self.factory


@dataclass
class StubImporter:
    """An importer that declares a claim and hands back what the test set up.

    Parameters
    ----------
    name : str
        The registered name and the key of the entry it yields by default.
    extensions : tuple of str, optional
        Suffixes it answers for. Defaults to ``(".pdf",)``.
    title : str, optional
        Title of the default entry. Defaults to ``"record"``.
    signatures : tuple of Signature, optional
        Declared detection signatures; empty when it declares none.
    priority : int, optional
        Tie-breaker among equally specific signatures; lower wins. Defaults to ``0``.
    sniff : callable or None, optional
        Heuristic asked when no signature matched. Defaults to ``None``.
    entries : list of ImportedEntry or None, optional
        Entries to return. ``None`` (the default) yields one entry from ``name`` and
        ``title``; an empty list yields none, as a file with nothing usable would.
    warnings : tuple of str, optional
        Warnings returned alongside the entries. Empty by default.
    loads : list of pathlib.Path, optional
        Every path ``load`` was called with, so a test can prove no read ran.
    """

    name: str
    extensions: tuple[str, ...] = (".pdf",)
    title: str = "record"
    signatures: tuple[Signature, ...] = ()
    priority: int = 0
    sniff: Callable[[str], bool] | None = None
    entries: list[ImportedEntry] | None = None
    warnings: tuple[str, ...] = ()
    loads: list[Path] = field(default_factory=list)

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        self.loads.append(path)
        if self.entries is not None:
            return list(self.entries), list(self.warnings)
        return (
            [ImportedEntry(key=self.name, type="article", fields={"title": self.title})],
            list(self.warnings),
        )


class LegacyImporter:
    """An importer written before signatures existed: name, extensions, load."""

    name = "plain"
    extensions: tuple[str, ...] = (".bib",)

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        return [ImportedEntry(key="plain", type="article", fields={"title": "Plain"})], []


class CountingRepository(DirectoryRepository):
    """A directory store that counts writes and scans, for the no-write assertions."""

    def __init__(self, layout: DefaultLayout) -> None:
        super().__init__(layout)
        self.saves = 0
        self.scans = 0
        self.reconciles = 0
        self.organizes = 0

    def all(self) -> list[Reference]:
        self.scans += 1
        return super().all()

    def save(self, reference: Reference) -> None:
        self.saves += 1
        super().save(reference)

    def reconcile(self):  # type: ignore[no-untyped-def]
        self.reconciles += 1
        return super().reconcile()

    def organize(self, reference: Reference) -> tuple[Path, Path] | None:
        self.organizes += 1
        return super().organize(reference)
