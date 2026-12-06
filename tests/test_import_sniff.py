"""Heuristic importers get the last word.

A format that cannot be written down as a signature may be recognised by a ``sniff``
heuristic. It is asked only after every declared signature failed, it competes with other
heuristics by priority and name, and a heuristic that raises costs the attempt, not the
import.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from pyrefman import ReferenceManager
from pyrefman.core.importing import ImportedEntry
from pyrefman.core.selection import Signature
from pyrefman.plugins import Registry


@dataclass
class StubImporter:
    """An importer that declares a claim, optionally a signature and a heuristic."""

    name: str
    extensions: tuple[str, ...] = (".pdf",)
    title: str = "record"
    signatures: tuple[Signature, ...] = ()
    priority: int = 0
    sniff: Callable[[str], bool] | None = None

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        return (
            [ImportedEntry(key=self.name, type="article", fields={"title": self.title})],
            [],
        )


def write(tmp_path: Path, name: str, body: str) -> Path:
    path = tmp_path / name
    path.write_text(body, encoding="utf-8")
    return path


def manager_with(tmp_path: Path, *importers: object) -> ReferenceManager:
    registry = Registry()
    for importer in importers:
        registry.register("importers", importer)
    return ReferenceManager(tmp_path / "library", registry=registry)


PDF_TEXT = "Some Publisher One\nCitation export of a paper\n"


def test_a_heuristic_receives_the_file_when_no_signature_matched(tmp_path: Path) -> None:
    by_signature = StubImporter(
        name="signature",
        signatures=(Signature(kind="prefix", value="<mods"),),
    )
    by_heuristic = StubImporter(
        name="heuristic",
        title="Sniffed record",
        sniff=lambda head: head.startswith("Some Publisher One"),
    )
    manager = manager_with(tmp_path, by_signature, by_heuristic)

    report = manager.import_from(write(tmp_path, "refs.pdf", PDF_TEXT))

    assert [reference.citation_key for reference in manager.find("Sniffed record")] == ["heuristic"]
    assert len(report.added) == 1


def test_lower_priority_wins_between_heuristics(tmp_path: Path) -> None:
    relaxed = StubImporter(
        name="relaxed",
        title="Relaxed record",
        priority=5,
        sniff=lambda head: True,
    )
    eager = StubImporter(
        name="eager",
        title="Eager record",
        priority=1,
        sniff=lambda head: True,
    )
    manager = manager_with(tmp_path, relaxed, eager)

    manager.import_from(write(tmp_path, "refs.pdf", PDF_TEXT))

    assert [reference.citation_key for reference in manager.find("Eager record")] == ["eager"]


def test_the_importer_name_breaks_a_heuristic_tie(tmp_path: Path) -> None:
    zeta = StubImporter(name="zeta", title="Zeta record", sniff=lambda head: True)
    alpha = StubImporter(name="alpha", title="Alpha record", sniff=lambda head: True)
    manager = manager_with(tmp_path, zeta, alpha)

    manager.import_from(write(tmp_path, "refs.pdf", PDF_TEXT))

    assert [reference.citation_key for reference in manager.find("Alpha record")] == ["alpha"]


def test_a_signature_beats_a_heuristic_whatever_the_order_and_priority(
    tmp_path: Path,
) -> None:
    by_heuristic = StubImporter(
        name="heuristic",
        title="Heuristic record",
        priority=-100,
        sniff=lambda head: True,
    )
    by_signature = StubImporter(
        name="signature",
        title="Signature record",
        priority=100,
        signatures=(Signature(kind="prefix", value="Some Publisher"),),
    )
    manager = manager_with(tmp_path, by_heuristic, by_signature)

    manager.import_from(write(tmp_path, "refs.pdf", PDF_TEXT))

    assert [reference.citation_key for reference in manager.find("Signature record")] == [
        "signature"
    ]
    assert manager.find("Heuristic record") == []


def test_no_heuristic_runs_when_a_signature_already_decided(tmp_path: Path) -> None:
    def refuse(head: str) -> bool:
        raise AssertionError("a heuristic must not run when a signature decided")

    sniffer = StubImporter(name="sniffer", title="Sniffed record", sniff=refuse)
    by_signature = StubImporter(
        name="signature",
        title="Signature record",
        signatures=(Signature(kind="prefix", value="Some Publisher"),),
    )
    manager = manager_with(tmp_path, sniffer, by_signature)

    report = manager.import_from(write(tmp_path, "refs.pdf", PDF_TEXT))

    assert report.warnings == []
    assert [reference.citation_key for reference in manager.find("Signature record")] == [
        "signature"
    ]


def test_a_raising_heuristic_is_noted_and_the_next_candidate_wins(tmp_path: Path) -> None:
    def broken(head: str) -> bool:
        raise ValueError("damaged export")

    broken_importer = StubImporter(name="broken", title="Broken record", sniff=broken)
    working = StubImporter(name="working", title="Working record", sniff=lambda head: True)
    manager = manager_with(tmp_path, broken_importer, working)

    report = manager.import_from(write(tmp_path, "refs.pdf", PDF_TEXT))

    assert [reference.citation_key for reference in manager.find("Working record")] == ["working"]
    assert report.warnings == ["refs.pdf: broken sniff failed: damaged export"]


def test_a_heuristic_receives_the_decoded_head(tmp_path: Path) -> None:
    seen: list[str] = []

    def remember(head: str) -> bool:
        seen.append(head)
        return True

    sniffer = StubImporter(name="heuristic", sniff=remember)
    other = StubImporter(name="other", sniff=lambda head: False)
    manager = manager_with(tmp_path, sniffer, other)
    source = write(tmp_path, "refs.pdf", PDF_TEXT)

    manager.import_from(source)

    assert seen == [PDF_TEXT]


def test_the_runner_up_heuristic_is_named_in_the_import_report(tmp_path: Path) -> None:
    alpha = StubImporter(name="alpha", title="Alpha record", sniff=lambda head: True)
    beta = StubImporter(name="beta", title="Beta record", sniff=lambda head: True)
    manager = manager_with(tmp_path, alpha, beta)

    report = manager.import_from(write(tmp_path, "refs.pdf", PDF_TEXT))

    assert report.warnings == ["refs.pdf: also matched by beta"]
    assert [reference.citation_key for reference in manager.find("Alpha record")] == ["alpha"]


def test_an_importer_whose_signature_missed_may_still_sniff(tmp_path: Path) -> None:
    hybrid = StubImporter(
        name="hybrid",
        extensions=(".xml",),
        title="Hybrid record",
        signatures=(Signature(kind="prefix", value="<mods"),),
        sniff=lambda head: head.startswith("Some Publisher One"),
    )
    other = StubImporter(
        name="other",
        extensions=(".xml",),
        signatures=(Signature(kind="prefix", value="<endnote"),),
    )
    manager = manager_with(tmp_path, hybrid, other)

    manager.import_from(write(tmp_path, "refs.xml", PDF_TEXT))

    assert [reference.citation_key for reference in manager.find("Hybrid record")] == ["hybrid"]
