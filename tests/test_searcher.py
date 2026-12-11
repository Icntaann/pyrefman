"""The façade takes a Searcher; the core still decides what matches.

A Searcher narrows the candidates. It may return too many, and it must never return too
few, so every answer it gives is passed through ``matches`` and the one ranking tuple. This
file tests the seam a Searcher plugs into, with a stand-in that returns the whole library in
the wrong order: the façade must ask it with the query it parsed and must return the scan's
answer.
"""

from __future__ import annotations

from pathlib import Path

from pyrefman import Query, Reference, ReferenceManager
from pyrefman.plugins import Registry

WIDGETS = {
    "title": "On Widgets",
    "author": [{"family": "Smith", "given": "Jane"}],
    "issued": {"date-parts": [[2020]]},
}

GADGETS = {
    "title": "On Gadgets",
    "author": [{"family": "Jones", "given": "Ada"}],
    "issued": {"date-parts": [[2021]]},
}


class EverythingSearcher:
    """A Searcher that narrows nothing and answers in the reverse order.

    Parameters
    ----------
    references : list of Reference
        The candidates every call returns, in the order it was given.
    """

    def __init__(self, references: list[Reference]) -> None:
        self.references = references
        self.queries: list[Query] = []

    def candidates(self, query: Query) -> list[Reference]:
        """Remember the query and return every reference, latest first.

        Parameters
        ----------
        query : Query
            The question the core will evaluate.

        Returns
        -------
        list of Reference
            Every reference this searcher was given, in reverse order.
        """
        self.queries.append(query)
        return list(reversed(self.references))


def library(tmp_path: Path) -> ReferenceManager:
    return ReferenceManager(tmp_path / "library", registry=Registry())


def test_find_asks_the_searcher_and_returns_the_scan_answer(tmp_path: Path) -> None:
    scanned = library(tmp_path)
    scanned.add(WIDGETS, type="article-journal", key="smith2020")
    scanned.add(GADGETS, type="article-journal", key="jones2021")
    expected = [reference.citation_key for reference in scanned.find("widgets")]

    searcher = EverythingSearcher(scanned.repository.all())
    narrowed = ReferenceManager(tmp_path / "library", registry=Registry(), searcher=searcher)

    assert [reference.citation_key for reference in narrowed.find("widgets")] == expected
    assert searcher.queries == [Query.term("widgets")], "the parsed value, not the text"


def test_the_searcher_is_visible_and_replaceable(tmp_path: Path) -> None:
    manager = library(tmp_path)
    manager.add(WIDGETS, type="article-journal", key="smith2020")
    searcher = EverythingSearcher(manager.repository.all())

    manager.searcher = searcher

    assert manager.searcher is searcher
    manager.searcher = None
    assert manager.searcher is None, "none means the scan"
