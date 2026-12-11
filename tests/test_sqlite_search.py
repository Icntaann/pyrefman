"""The SQLite store narrows, and the core still decides.

The scan is the oracle. Every test here asks the same question of a library read whole and
of one the stored search text narrowed, and demands the same references in the same order.
A searcher that returns too much is merely slow; one that returns too little shows up here.
"""

from __future__ import annotations

import json
import random
import shutil
import sqlite3
import sys
import time
from dataclasses import replace
from pathlib import Path

from support import paper

from pyrefman import Query, Reference, ReferenceManager
from pyrefman.adapters.sqlite import ID_BATCH, STRUCTURE_VERSION, SqliteRepository
from pyrefman.core.fields import search_text
from pyrefman.core.fold import FOLD_VERSION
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
    "container-title:Nature",
    "attachment:widgets.pdf",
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
    store, repository = stored(tmp_path, scan)

    assert repository.search_status().mode == "trigram", "the index is what narrows here"
    for text in generated_queries(rng):
        assert keys(store.find(text)) == keys(scan.find(text)), text


def test_a_query_value_is_answered_alike_too(tmp_path: Path) -> None:
    rng = random.Random(SEED)
    scan = scanned(tmp_path, generated_records(rng))
    store, _ = stored(tmp_path, scan)

    query = Query.term("widgets") | (
        Query.field("author", value="smith") & Query.field("year", ">=", "2000")
    )
    assert keys(store.find(query)) == keys(scan.find(query))


def test_a_short_term_answers_like_the_scan(tmp_path: Path) -> None:
    rng = random.Random(SEED)
    scan = scanned(tmp_path, generated_records(rng))
    store, _ = stored(tmp_path, scan)

    for text in ("a", "on", "of", "author:ki", "title:a", "on and a"):
        assert keys(store.find(text)) == keys(scan.find(text)), text


def test_a_narrowing_that_exceeds_one_id_batch_answers_every_row(tmp_path: Path) -> None:
    # The batch keeps SQLite's parameter list short. Seeding more records than one batch
    # holds puts the boundary in the way of the answer, and the answer must not depend on
    # how many batches there were.
    count = ID_BATCH + 25
    records = [{"title": f"Widgets {index}"} for index in range(count)]
    scan = scanned(tmp_path, records)
    store, _ = stored(tmp_path, scan)

    assert len(scan.find("widgets")) == count, "the narrowing leaves more than one batch"
    assert keys(store.find("widgets")) == keys(scan.find("widgets"))


def sqlite_library(tmp_path: Path) -> tuple[ReferenceManager, SqliteRepository]:
    repository = SqliteRepository(tmp_path / "library.sqlite")
    manager = ReferenceManager(
        tmp_path / "store",
        repository=repository,
        registry=Registry(),
        searcher=repository.searcher(),
    )
    return manager, repository


def test_adding_rewriting_and_deleting_keep_the_stored_text_in_step(tmp_path: Path) -> None:
    manager, repository = sqlite_library(tmp_path)
    assert repository.search_status().mode == "trigram"
    reference = manager.add(
        {"title": "On Widgets", "author": [{"family": "Smith", "given": "Jane"}]},
        type="article-journal",
        key="smith2020",
    )
    assert reference is not None
    assert keys(manager.find("widgets")) == ["smith2020"]

    rewritten = replace(reference, fields={**reference.fields, "title": "Quantum Networks"})
    manager.repository.save(rewritten)

    assert manager.find("widgets") == [], "the old text is gone"
    assert keys(manager.find("quantum")) == ["smith2020"], "the new text is there"

    manager.repository.delete(rewritten)

    assert manager.find("quantum") == []


def test_a_merge_updates_the_stored_text(tmp_path: Path) -> None:
    manager, repository = sqlite_library(tmp_path)
    assert repository.search_status().mode == "trigram"
    manager.add(
        {"title": "On Widgets", "author": [{"family": "Smith", "given": "Jane"}]},
        type="article-journal",
        key="smith2020",
    )
    manager.add(
        {
            "title": "A Gadget Study",
            "author": [{"family": "Jones", "given": "Ada"}],
            "DOI": "10.1234/gadget",
        },
        type="article-journal",
        key="jones2021",
    )
    assert keys(manager.find("10.1234/gadget")) == ["jones2021"]

    manager.merge("smith2020", "jones2021")

    assert keys(manager.find("10.1234/gadget")) == ["smith2020"], "the survivor took it over"


def test_check_reports_the_trigram_mode_and_a_current_index(tmp_path: Path) -> None:
    manager, _ = sqlite_library(tmp_path)
    manager.add(
        {"title": "On Widgets", "author": [{"family": "Smith", "given": "Jane"}]},
        type="article-journal",
        key="smith2020",
    )

    report = manager.check()

    assert report.search is not None
    assert (report.search.mode, report.search.current, report.search.problem) == (
        "trigram",
        True,
        None,
    )
    assert report.clean, "total and clean stay about layout findings"


def test_storage_contract_a_stale_row_makes_check_name_the_problem(tmp_path: Path) -> None:
    """The subject is the stored row: the fold version is edited directly."""
    manager, repository = sqlite_library(tmp_path)
    reference = manager.add(
        {"title": "On Widgets", "author": [{"family": "Smith", "given": "Jane"}]},
        type="article-journal",
        key="smith2020",
    )
    assert reference is not None
    connection = sqlite3.connect(str(repository.path))
    connection.execute(
        "UPDATE bib_references SET fold_version = ? WHERE id = ?",
        (FOLD_VERSION - 1, reference.id),
    )
    connection.commit()
    connection.close()

    report = manager.check()

    assert report.search is not None
    assert report.search.mode == "text"
    assert report.search.current is False
    assert report.search.problem is not None
    assert "smith2020" in report.search.problem
    assert report.clean, "a stale text is a search finding, not a layout one"


# --- storage contract: the rows these tests edit directly are not reachable otherwise ---


def row_of(path: Path, reference_id: str) -> tuple[str, int]:
    connection = sqlite3.connect(str(path))
    row = connection.execute(
        "SELECT search_text, fold_version FROM bib_references WHERE id = ?", (reference_id,)
    ).fetchone()
    connection.close()
    assert row is not None
    return row[0], row[1]


def test_storage_contract_a_row_written_under_an_old_fold_is_rebuilt_on_open(
    tmp_path: Path,
) -> None:
    """The subject is the stored row: its text and fold version are edited directly."""
    rng = random.Random(SEED)
    scan = scanned(tmp_path, generated_records(rng))
    _, repository = stored(tmp_path, scan)
    reference = repository.find_by_key("key0")
    assert reference is not None
    repository.close()

    connection = sqlite3.connect(str(repository.path))
    connection.execute(
        "UPDATE bib_references SET search_text = 'nothing useful', fold_version = ? WHERE id = ?",
        (FOLD_VERSION - 1, reference.id),
    )
    connection.commit()
    connection.close()

    assert keys(scan.find("widgets")), "the scan is the reference answer"
    with SqliteRepository(repository.path) as reopened:
        manager = ReferenceManager(
            tmp_path / "store",
            repository=reopened,
            registry=Registry(),
            searcher=reopened.searcher(),
        )
        assert keys(manager.find("widgets")) == keys(scan.find("widgets"))

    assert row_of(repository.path, reference.id) == (search_text(reference), FOLD_VERSION)


def test_storage_contract_deleting_the_stored_text_is_repaired_on_open(tmp_path: Path) -> None:
    """The subject is the stored row: its search text is blanked directly."""
    rng = random.Random(SEED)
    scan = scanned(tmp_path, generated_records(rng))
    _, repository = stored(tmp_path, scan)
    repository.close()

    connection = sqlite3.connect(str(repository.path))
    connection.execute("UPDATE bib_references SET search_text = ''")
    connection.commit()
    connection.close()

    with SqliteRepository(repository.path) as reopened:
        manager = ReferenceManager(
            tmp_path / "store",
            repository=reopened,
            registry=Registry(),
            searcher=reopened.searcher(),
        )
        for text in generated_queries(rng):
            assert keys(manager.find(text)) == keys(scan.find(text)), text


def test_storage_contract_a_table_without_the_search_columns_is_repaired_on_open(
    tmp_path: Path,
) -> None:
    """The subject is the database file: an older table is written without the columns."""
    scan = ReferenceManager(tmp_path / "scan", registry=Registry())
    scan.add(
        {"title": "On Widgets", "author": [{"family": "Smith", "given": "Jane"}]},
        type="article-journal",
        key="smith2020",
    )
    (reference,) = scan.find("")

    database = tmp_path / "legacy.sqlite"
    connection = sqlite3.connect(str(database))
    connection.executescript(
        "CREATE TABLE bib_references ("
        "id TEXT PRIMARY KEY, citation_key TEXT NOT NULL, type TEXT NOT NULL, "
        "document TEXT NOT NULL);"
        "CREATE TABLE bib_reference_keys ("
        "key TEXT PRIMARY KEY, reference_id TEXT NOT NULL, is_alias INTEGER NOT NULL);"
    )
    connection.execute(
        "INSERT INTO bib_references VALUES (?, ?, ?, ?)",
        (
            reference.id,
            reference.citation_key,
            reference.type,
            json.dumps(reference.to_csl(), ensure_ascii=False),
        ),
    )
    for key in reference.all_keys():
        connection.execute(
            "INSERT INTO bib_reference_keys VALUES (?, ?, ?)",
            (key, reference.id, int(key != reference.citation_key)),
        )
    connection.commit()
    connection.close()

    with SqliteRepository(database) as repository:
        manager = ReferenceManager(
            tmp_path / "store",
            repository=repository,
            registry=Registry(),
            searcher=repository.searcher(),
        )
        assert keys(manager.find("widgets")) == ["smith2020"]

    connection = sqlite3.connect(str(database))
    columns = {row[1] for row in connection.execute("PRAGMA table_info(bib_references)")}
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    connection.close()

    assert {"search_text", "fold_version"} <= columns
    assert version == STRUCTURE_VERSION
    assert row_of(database, reference.id) == (search_text(reference), FOLD_VERSION)


# --- the trigram projection: parity, upkeep, rebuild, fallback and its cost ---


def test_the_index_holds_the_folded_text_so_a_query_reaches_another_spelling(
    tmp_path: Path,
) -> None:
    manager, repository = sqlite_library(tmp_path)
    manager.add(
        {"title": "Müller und Größen", "author": [{"family": "Schmidt", "given": "Jürgen"}]},
        type="article-journal",
        key="muller2020",
    )

    assert repository.search_status().mode == "trigram"
    for text in ("muller", "MÜLLER", "grossen", "GRÖSSEN", "jurgen"):
        assert keys(manager.find(text)) == ["muller2020"], text


def test_storage_contract_a_stale_index_entry_does_not_change_an_answer(
    tmp_path: Path,
) -> None:
    """The subject is the projection: a row is inserted into it directly."""
    rng = random.Random(SEED)
    scan = scanned(tmp_path, generated_records(rng))
    store, repository = stored(tmp_path, scan)
    queries = generated_queries(rng)
    before = {text: keys(store.find(text)) for text in queries}

    connection = sqlite3.connect(str(repository.path))
    connection.execute(
        "INSERT INTO bib_search(reference_id, search_text) VALUES ('gone', 'widgets')"
    )
    connection.commit()
    connection.close()

    for text in queries:
        assert keys(store.find(text)) == before[text], text


def test_storage_contract_rebuilding_the_index_from_the_stored_text_keeps_the_answers(
    tmp_path: Path,
) -> None:
    """The subject is the projection: it is emptied directly and must heal on open."""
    rng = random.Random(SEED)
    scan = scanned(tmp_path, generated_records(rng))
    store, repository = stored(tmp_path, scan)
    queries = generated_queries(rng)
    before = {text: keys(store.find(text)) for text in queries}
    repository.close()

    connection = sqlite3.connect(str(repository.path))
    connection.execute("DELETE FROM bib_search")
    connection.commit()
    connection.close()

    with SqliteRepository(repository.path) as reopened:
        assert reopened.search_status().mode == "trigram"
        store = ReferenceManager(
            tmp_path / "store",
            repository=reopened,
            registry=Registry(),
            searcher=reopened.searcher(),
        )
        for text in queries:
            assert keys(store.find(text)) == before[text], text


def test_storage_contract_an_index_filled_under_an_older_fold_is_rebuilt_on_open(
    tmp_path: Path,
) -> None:
    """The subject is the projection: its rows and the fold it was filled under are edited."""
    rng = random.Random(SEED)
    scan = scanned(tmp_path, generated_records(rng))
    store, repository = stored(tmp_path, scan)
    queries = generated_queries(rng)
    before = {text: keys(store.find(text)) for text in queries}
    repository.close()

    connection = sqlite3.connect(str(repository.path))
    connection.execute("UPDATE bib_search SET search_text = 'nothing useful'")
    connection.execute(
        "UPDATE bib_meta SET value = ? WHERE key = ?",
        (str(FOLD_VERSION - 1), "search_index_fold_version"),
    )
    connection.commit()
    connection.close()

    with SqliteRepository(repository.path) as reopened:
        assert reopened.search_status().mode == "trigram"
        store = ReferenceManager(
            tmp_path / "store",
            repository=reopened,
            registry=Registry(),
            searcher=reopened.searcher(),
        )
        for text in queries:
            assert keys(store.find(text)) == before[text], text


def test_storage_contract_deleting_the_index_table_and_reopening_heals_it(tmp_path: Path) -> None:
    """The subject is the database file: the projection table is dropped directly."""
    rng = random.Random(SEED)
    scan = scanned(tmp_path, generated_records(rng))
    store, repository = stored(tmp_path, scan)
    queries = generated_queries(rng)
    before = {text: keys(store.find(text)) for text in queries}
    repository.close()

    connection = sqlite3.connect(str(repository.path))
    connection.execute("DROP TABLE bib_search")
    connection.commit()
    connection.close()

    with SqliteRepository(repository.path) as reopened:
        assert reopened.search_status().mode == "trigram"
        store = ReferenceManager(
            tmp_path / "store",
            repository=reopened,
            registry=Registry(),
            searcher=reopened.searcher(),
        )
        for text in queries:
            assert keys(store.find(text)) == before[text], text


def test_without_fts5_every_query_answers_like_the_scan(tmp_path: Path) -> None:
    rng = random.Random(SEED)
    scan = scanned(tmp_path, generated_records(rng))
    repository = SqliteRepository(tmp_path / "library.sqlite", trigram=False)
    for reference in scan.repository.all():
        repository.save(reference)
    store = ReferenceManager(
        tmp_path / "store",
        repository=repository,
        registry=Registry(),
        searcher=repository.searcher(),
    )

    status = repository.search_status()
    assert (status.mode, status.current) == ("text", True)
    assert status.problem is not None and "FTS5" in status.problem
    for text in generated_queries(rng):
        assert keys(store.find(text)) == keys(scan.find(text)), text


def test_a_store_written_without_the_index_is_indexed_when_reopened(tmp_path: Path) -> None:
    database = tmp_path / "library.sqlite"
    with SqliteRepository(database, trigram=False) as repository:
        manager = ReferenceManager(
            tmp_path / "store",
            repository=repository,
            registry=Registry(),
            searcher=repository.searcher(),
        )
        manager.add(
            {"title": "On Widgets", "author": [{"family": "Smith", "given": "Jane"}]},
            type="article-journal",
            key="smith2020",
        )
        assert repository.search_status().mode == "text"

    with SqliteRepository(database) as reopened:
        manager = ReferenceManager(
            tmp_path / "store",
            repository=reopened,
            registry=Registry(),
            searcher=reopened.searcher(),
        )
        assert reopened.search_status().mode == "trigram"
        assert keys(manager.find("widgets")) == ["smith2020"]


def seed_ten_thousand(path: Path, count: int) -> None:
    """Write rows in one transaction; the projection follows through its triggers.

    Parameters
    ----------
    path : pathlib.Path
        The database to fill. It must already carry the schema and triggers.
    count : int
        How many records to write. Every hundredth title holds ``Quasar``.
    """
    seed = SqliteRepository(path)
    seed.close()
    connection = sqlite3.connect(str(path))
    with connection:
        for index in range(count):
            reference = Reference.create(
                type="article-journal",
                citation_key=f"key{index}",
                fields={
                    "title": f"{'Quasar' if index % 100 == 0 else 'Widgets'} {index}",
                    "author": [{"family": "Smith", "given": "Jane"}],
                    "issued": {"date-parts": [[2000 + index % 25]]},
                },
            )
            connection.execute(
                "INSERT INTO bib_references "
                "(id, citation_key, type, document, search_text, fold_version) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    reference.id,
                    reference.citation_key,
                    reference.type,
                    json.dumps(reference.to_csl(), ensure_ascii=False),
                    search_text(reference),
                    FOLD_VERSION,
                ),
            )
    connection.close()


def best_query_milliseconds(manager: ReferenceManager, text: str, runs: int = 5) -> float:
    """Time one field query, warmed once and taken as the best of several runs.

    Parameters
    ----------
    manager : ReferenceManager
        The library whose store answers.
    text : str
        The query text.
    runs : int, optional
        How often to time it after the warm-up.

    Returns
    -------
    float
        The fastest run, in milliseconds.
    """
    manager.find(text)
    samples: list[float] = []
    for _ in range(runs):
        start = time.perf_counter()
        manager.find(text)
        samples.append((time.perf_counter() - start) * 1000)
    return min(samples)


def test_storage_contract_ten_thousand_records_answer_a_field_query_under_the_committed_times(
    tmp_path: Path,
) -> None:
    """The subject is the query path; the rows are seeded in one transaction, not saved."""
    database = tmp_path / "large.sqlite"
    seed_ten_thousand(database, 10_000)
    fallback_database = tmp_path / "large-fallback.sqlite"
    shutil.copyfile(database, fallback_database)

    indexed_repository = SqliteRepository(database)
    indexed = ReferenceManager(
        tmp_path / "indexed",
        repository=indexed_repository,
        registry=Registry(),
        searcher=indexed_repository.searcher(),
    )
    fallback_repository = SqliteRepository(fallback_database, trigram=False)
    fallback = ReferenceManager(
        tmp_path / "fallback",
        repository=fallback_repository,
        registry=Registry(),
        searcher=fallback_repository.searcher(),
    )

    query = "title:quasar"
    expected = keys(indexed.find(query))
    assert expected == keys(fallback.find(query)), "the two paths answer alike"
    assert len(expected) == 100

    # Each path must prove the mode it measures: the timing below is a claim about the
    # trigram index and about comparing the stored text, not about whatever happened to run.
    indexed_search = indexed.check().search
    fallback_search = fallback.check().search
    assert indexed_search is not None and fallback_search is not None
    assert (indexed_search.mode, indexed_search.current) == ("trigram", True), (
        "the timed path has to be the trigram index"
    )
    assert (fallback_search.mode, fallback_search.current) == ("text", True), (
        "the timed path has to be the comparison over the stored text"
    )

    indexed_ms = best_query_milliseconds(indexed, query)
    fallback_ms = best_query_milliseconds(fallback, query)
    versions = f"SQLite {sqlite3.sqlite_version}, Python {sys.version.split()[0]}"
    assert indexed_ms < 50, (
        f"title:quasar over 10,000 records took {indexed_ms:.1f} ms with the trigram "
        f"index; the spec commits to under 50 ms ({versions})"
    )
    assert fallback_ms < 500, (
        f"title:quasar over 10,000 records took {fallback_ms:.1f} ms while comparing "
        f"the stored text; the spec commits to under 500 ms ({versions})"
    )
