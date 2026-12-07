"""Ovid detection: four text importers, one content signature each.

Each file is imported through a registry holding all four real dialects, in both
registration orders, so a file reaches its own importer because of its content.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pyrefman_tagged import IsiImporter, OvidImporter, ReferImporter, RefworksImporter
from tagged_support import write

from pyrefman import ReferenceManager
from pyrefman.plugins import Registry

IMPORTERS = {
    "isi": IsiImporter,
    "refworks": RefworksImporter,
    "refer": ReferImporter,
    "ovid": OvidImporter,
}

FILES = {
    "isi": "FN ISI Export Format\nVR 1.0\nPT J\nTI An ISI record\nER\n",
    "refworks": "RT Journal Article\nA1 Doe, Jane\nT1 A RefWorks record\n",
    "refer": "%0 Journal Article\n%A Doe, Jane\n%T A Refer record\n",
    "ovid": "<1>\nTitle\n  An Ovid record\nSource\n  Journal. 1(2):3-4, 2015.\n",
}

TITLES = {
    "isi": "An ISI record",
    "refworks": "A RefWorks record",
    "refer": "A Refer record",
    "ovid": "An Ovid record",
}

ORDERS = [list(IMPORTERS), list(reversed(IMPORTERS))]


@pytest.mark.parametrize("order", ORDERS, ids=["isi-first", "ovid-first"])
@pytest.mark.parametrize("name", list(FILES))
def test_each_text_file_reaches_its_own_importer(
    tmp_path: Path, name: str, order: list[str]
) -> None:
    registry = Registry()
    for dialect in order:
        registry.register("importers", IMPORTERS[dialect]())
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    report = manager.import_from(write(tmp_path / "in.txt", FILES[name]))

    assert [reference.title for reference in manager.find("")] == [TITLES[name]]
    assert len(report.added) == 1, report.warnings


def test_an_unrecognised_text_file_names_every_candidate(tmp_path: Path) -> None:
    registry = Registry()
    for importer in IMPORTERS.values():
        registry.register("importers", importer())
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    with pytest.raises(ValueError) as error:
        manager.import_from(write(tmp_path / "in.txt", "just prose\n"))

    message = str(error.value)
    assert "no importer recognised in.txt" in message
    for name in IMPORTERS:
        assert name in message, f"{name} is not named as a candidate"
    assert "fmt=" in message


def test_an_ambiguous_file_is_decided_by_rank_and_names_the_runner_up(
    tmp_path: Path,
) -> None:
    registry = Registry()
    for importer in IMPORTERS.values():
        registry.register("importers", importer())
    manager = ReferenceManager(tmp_path / "library", registry=registry)
    body = "%0 Journal Article\nRT Journal Article\n%T A contested record\n"

    report = manager.import_from(write(tmp_path / "in.txt", body))

    assert [reference.title for reference in manager.find("")] == ["A contested record"]
    assert any("also matched by refworks" in line for line in report.warnings), (
        f"the runner-up is not named: {report.warnings}"
    )
