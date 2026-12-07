"""Ovid detection: four text importers, one content signature each.

The sibling dialects are stand-ins with the signatures they will declare, so the test stays
honest about the contest without importing a module this branch does not carry yet.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from ovid_support import manager_at, write
from pyrefman_tagged import OvidImporter

from pyrefman import ReferenceManager
from pyrefman.core.selection import Signature
from pyrefman.plugins import Registry

ISI_FILE = "FN ISI Export Format\nVR 1.0\nPT J\nTI An ISI record\nER\n"
REFWORKS_FILE = "RT Journal Article\nA1 Doe, Jane\nT1 A RefWorks record\n"
REFER_FILE = "%0 Journal Article\n%A Doe, Jane\n%T A Refer record\n"
OVID_FILE = "<1>\nTitle\n  An Ovid record\nSource\n  Journal. 1(2):3-4, 2015.\n"


class OtherImporter:
    """A text importer that must not be chosen for an Ovid file."""

    priority = 0

    def __init__(self, name: str, signature: str) -> None:
        self.name = name
        self.extensions = (".txt",)
        self.signatures = (Signature(kind="regex", value=signature),)

    def load(self, path: Path) -> tuple[list[object], list[str]]:
        """Fail loudly: another importer's file reached this one."""
        raise AssertionError(f"{path.name} was read by {self.name}")


def contest(root: Path) -> ReferenceManager:
    """A registry with the three sibling signatures and the real Ovid importer."""
    return manager_at(
        root,
        OtherImporter("isi", r"(?m)^FN ISI Export Format"),
        OtherImporter("refworks", r"(?m)^RT[ \t]"),
        OtherImporter("refer", r"(?m)^%0[ \t]"),
    )


@pytest.mark.parametrize(
    ("name", "body", "title"),
    [
        ("isi", ISI_FILE, "An ISI record"),
        ("refworks", REFWORKS_FILE, "A RefWorks record"),
        ("refer", REFER_FILE, "A Refer record"),
        ("ovid", OVID_FILE, "An Ovid record"),
    ],
)
def test_each_text_file_reaches_its_own_importer(
    tmp_path: Path, name: str, body: str, title: str
) -> None:
    registry = Registry()
    for importer in (
        OtherImporter("isi", r"(?m)^FN ISI Export Format"),
        OtherImporter("refworks", r"(?m)^RT[ \t]"),
        OtherImporter("refer", r"(?m)^%0[ \t]"),
        OvidImporter(),
    ):
        registry.register("importers", importer)
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    if name == "ovid":
        report = manager.import_from(write(tmp_path / "in.txt", body))
        assert [reference.title for reference in manager.find("")] == [title]
        assert report.added, report.warnings
    else:
        with pytest.raises(AssertionError, match=f"read by {name}"):
            manager.import_from(write(tmp_path / "in.txt", body))


def test_registration_order_does_not_decide_the_winner(tmp_path: Path) -> None:
    registry = Registry()
    registry.register("importers", OvidImporter())
    registry.register("importers", OtherImporter("isi", r"(?m)^FN ISI Export Format"))
    manager = ReferenceManager(tmp_path / "library", registry=registry)

    manager.import_from(write(tmp_path / "in.txt", OVID_FILE))

    assert [reference.title for reference in manager.find("")] == ["An Ovid record"]


def test_an_unrecognised_text_file_names_every_candidate(tmp_path: Path) -> None:
    manager = contest(tmp_path / "library")
    path = write(tmp_path / "in.txt", "just prose\n")

    with pytest.raises(ValueError) as error:
        manager.import_from(path)

    message = str(error.value)
    assert "no importer recognised in.txt" in message
    for name in ("isi", "refworks", "refer", "ovid"):
        assert name in message, f"{name} is not named as a candidate"
    assert "fmt=" in message
