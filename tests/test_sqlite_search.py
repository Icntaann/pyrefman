"""The SQLite store narrows, and the core still decides.

The scan is the oracle. Every test here asks the same question of a library read whole and
of one the stored search text narrowed, and demands the same references in the same order.
A searcher that returns too much is merely slow; one that returns too little shows up here.
"""

from __future__ import annotations

import random
from pathlib import Path

from support import paper

from pyrefman import Query, Reference, ReferenceManager
from pyrefman.adapters.sqlite import SqliteRepository
from pyrefman.plugins import Registry

#: Seeded, so a failure names the records and query that produced it.
SEED = 20201211

TITLE_WORDS = (
    "Widgets",
    "Gadgets",
    "Müller",
    "Größen",
    "Quantum",
    "Field",
    "Theory",
    "Networks",
    "Über",
    "Straße",
    "Katalog",
)
FAMILIES = ("Smith", "Jones", "Müller", "Schmidt", "Kim")
GIVENS = ("Jane", "Ada", "Jürgen", "Linus", "Grace")
CONTAINERS = ("Nature", "Journal of Widgets", "Konferenzband")
COLLECTIONS = (["Konferenzen/2024"], ["Reading list"], ["Konferenzen"], [])

#: Every shape the differential compares: plain terms (some shorter than a trigram),
#: field comparisons of every kind, and the three ways to combine them.
ATOMS = (
    "widgets",
    "muller",
    "smith",
    "jane",
    "nature",
    "konferenzen",
    "author:smith",
    "author:muller",
    "title:widgets",
    "year:2020",
    "year:>=2000",
    "DOI:10.1234",
    "collection:Konferenzen",
    "type:article-journal",
    "on",
    "a",
    "of",
)


def generated_records(rng: random.Random, count: int = 12) -> list[dict[str, object]]:
    """Build records that carry every spelling the register can name.

    Parameters
    ----------
    rng : random.Random
        The seeded generator, so the same run builds the same library.
    count : int, optional
        How many records to build.

    Returns
    -------
    list of dict
        CSL fields, each record unique by title and DOI.
    """
    records: list[dict[str, object]] = []
    for index in range(count):
        records.append(
            {
                "title": f"{rng.choice(TITLE_WORDS)} {rng.choice(TITLE_WORDS)} {index}",
                "author": [
                    {
                        "family": rng.choice(FAMILIES),
                        "given": rng.choice(GIVENS),
                    }
                ],
                "issued": {"date-parts": [[rng.randint(1990, 2024)]]},
                "DOI": f"10.1234/record-{index}",
                "container-title": rng.choice(CONTAINERS),
                "volume": str(rng.randint(1, 40)),
            }
        )
    return records


def generated_queries(rng: random.Random) -> list[str]:
    """Build the questions the two paths are asked.

    Parameters
    ----------
    rng : random.Random
        The seeded generator.

    Returns
    -------
    list of str
        Query text covering terms, every field kind and the algebra.
    """
    queries = ["", *ATOMS]
    for _ in range(30):
        left, right = rng.sample(ATOMS, 2)
        queries.append(f"{left}{rng.choice([' and ', ' or '])}{right}")
    for _ in range(8):
        atom = rng.choice(ATOMS)
        queries.append(f"not {atom}")
        queries.append(f"-{atom}")
        queries.append(f"({atom} or {rng.choice(ATOMS)}) and {rng.choice(ATOMS)}")
    return queries


def scanned(tmp_path: Path, records: list[dict[str, object]]) -> ReferenceManager:
    manager = ReferenceManager(tmp_path / "scan", registry=Registry())
    for index, fields in enumerate(records):
        manager.add(fields, type="article-journal", key=f"key{index}")
    manager.attach("key0", paper(tmp_path))
    return manager


def stored(tmp_path: Path, scan: ReferenceManager) -> tuple[ReferenceManager, SqliteRepository]:
    repository = SqliteRepository(tmp_path / "library.sqlite")
    for reference in scan.repository.all():
        repository.save(reference)
    manager = ReferenceManager(
        tmp_path / "store",
        repository=repository,
        registry=Registry(),
        searcher=repository.searcher(),
    )
    return manager, repository


def keys(references: list[Reference]) -> list[str]:
    return [reference.citation_key for reference in references]


def test_the_store_answers_every_generated_query_like_the_scan(tmp_path: Path) -> None:
    rng = random.Random(SEED)
    scan = scanned(tmp_path, generated_records(rng))
    store, _ = stored(tmp_path, scan)

    for text in generated_queries(rng):
        assert keys(store.find(text)) == keys(scan.find(text)), text


def test_a_query_value_is_answered_alike_too(tmp_path: Path) -> None:
    rng = random.Random(SEED)
    scan = scanned(tmp_path, generated_records(rng))
    store, _ = stored(tmp_path, scan)

    query = Query.term("widgets") | (Query.field("author", "smith") & Query.field("year", ">=2000"))
    assert keys(store.find(query)) == keys(scan.find(query))
