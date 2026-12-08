"""The TEI tables, exercised row by row.

TEI is export-only, and its two tables decide where a record's title and container sit:
an analytic type puts its own title in ``analytic`` and its venue in ``monogr``, and a
journal's venue is a ``j`` title rather than a ``m``. Each row is one exported document.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from pyrefman_tei import ANALYTIC_TYPES, JOURNAL_TYPES
from tei_support import manager_at

NS = "http://www.tei-c.org/ns/1.0"

NON_ANALYTIC = ["book", "thesis", "report", "dataset"]


def exported(tmp_path: Path, csl_type: str) -> ET.Element:
    manager = manager_at(tmp_path / "library")
    manager.add(
        {"title": "A Work", "container-title": "The Venue"},
        type=csl_type,
        key="work",
    )
    path = manager.export_to(tmp_path / "out.xml", fmt="tei")
    return ET.fromstring(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("csl", sorted(ANALYTIC_TYPES))
def test_an_analytic_type_puts_its_own_title_in_analytic(tmp_path: Path, csl: str) -> None:
    root = exported(tmp_path, csl)
    analytic = root.find(f".//{{{NS}}}biblStruct/{{{NS}}}analytic")
    assert analytic is not None
    title = analytic.find(f"{{{NS}}}title")
    assert title is not None and title.get("level") == "a"


@pytest.mark.parametrize("csl", sorted(ANALYTIC_TYPES))
def test_an_analytic_type_puts_its_venue_in_monogr(tmp_path: Path, csl: str) -> None:
    root = exported(tmp_path, csl)
    monogr = root.find(f".//{{{NS}}}biblStruct/{{{NS}}}monogr")
    assert monogr is not None
    title = monogr.find(f"{{{NS}}}title")
    assert title is not None and title.get("level") == ("j" if csl in JOURNAL_TYPES else "m")


@pytest.mark.parametrize("csl", NON_ANALYTIC)
def test_a_monographic_type_carries_its_title_in_monogr(tmp_path: Path, csl: str) -> None:
    root = exported(tmp_path, csl)
    bibl = root.find(f".//{{{NS}}}biblStruct")
    assert bibl is not None
    assert bibl.find(f"{{{NS}}}analytic") is None
    title = bibl.find(f".//{{{NS}}}monogr/{{{NS}}}title")
    assert title is not None and title.get("level") == "m"
