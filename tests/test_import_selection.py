"""Which importer reads a file, and what the caller is told about the choice.

Several plugins may claim one suffix. The file's content decides between them, a fixed
ranking decides between the matching claims, and a second claimant is never chosen in
silence: it becomes a note on the import report.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError, dataclass, field
from pathlib import Path

import pytest

from pyrefman import ReferenceManager
from pyrefman.core import selection
from pyrefman.core.importing import ImportedEntry
from pyrefman.core.selection import Selection, Signature, choose
from pyrefman.plugins import Registry

MODS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<!-- exported by an older tool -->
<mods xmlns="http://www.loc.gov/mods/v3" version="3.7">
  <titleInfo><title>On Widgets</title></titleInfo>
</mods>
"""

#: A head whose first byte is the element, for the literal-prefix kind.
MODS_PLAIN = '<mods xmlns="http://www.loc.gov/mods/v3"><titleInfo/></mods>\n'


@dataclass
class StubImporter:
    """An importer that declares its claim and hands back one titled entry."""

    name: str
    extensions: tuple[str, ...]
    title: str = "record"
    signatures: tuple[Signature, ...] = ()
    priority: int = 0
    entries: list[ImportedEntry] = field(default_factory=list)

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        if self.entries:
            return self.entries, []
        return [ImportedEntry(key=self.name, type="article", fields={"title": self.title})], []


class PlainImporter:
    """An importer written before signatures existed: name, extensions, load."""

    name = "plain"
    extensions: tuple[str, ...] = (".bib",)

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        return [ImportedEntry(key="plain", type="article", fields={"title": "Plain"})], []


def write(tmp_path: Path, name: str, body: str) -> Path:
    path = tmp_path / name
    path.write_text(body, encoding="utf-8")
    return path


def manager_with(tmp_path: Path, *importers: object) -> ReferenceManager:
    registry = Registry()
    for importer in importers:
        registry.register("importers", importer)
    return ReferenceManager(tmp_path / "library", registry=registry)


# --- the value ---------------------------------------------------------------


def test_a_signature_takes_exactly_the_three_kinds() -> None:
    for kind in ("prefix", "regex", "xml-root"):
        assert Signature(kind=kind, value="x").kind == kind

    with pytest.raises(ValueError, match="unknown signature kind"):
        Signature(kind="glob", value="*.xml")


def test_a_signature_is_frozen() -> None:
    signature = Signature(kind="prefix", value="@article")

    with pytest.raises(FrozenInstanceError):
        signature.value = "@book"  # type: ignore[misc]


# --- telling two claimants apart ---------------------------------------------


def test_two_xml_importers_are_told_apart_by_root_element(tmp_path: Path) -> None:
    mods = StubImporter(
        name="mods",
        extensions=(".xml",),
        title="MODS record",
        signatures=(Signature(kind="xml-root", value="mods"),),
    )
    endnote = StubImporter(
        name="endnote",
        extensions=(".xml",),
        title="EndNote record",
        signatures=(Signature(kind="xml-root", value="endnote"),),
    )
    manager = manager_with(tmp_path, mods, endnote)

    manager.import_from(write(tmp_path, "mods.xml", MODS_XML))
    manager.import_from(write(tmp_path, "endnote.xml", "<endnote><records/></endnote>"))

    assert [reference.citation_key for reference in manager.find("MODS record")] == ["mods"]
    assert [reference.citation_key for reference in manager.find("EndNote record")] == ["endnote"]


# --- the ranking -------------------------------------------------------------


def test_an_xml_root_beats_a_prefix(tmp_path: Path) -> None:
    by_prefix = StubImporter(
        name="prefix",
        extensions=(".xml",),
        signatures=(Signature(kind="prefix", value="<mods"),),
    )
    by_root = StubImporter(
        name="xml-root",
        extensions=(".xml",),
        signatures=(Signature(kind="xml-root", value="mods"),),
    )

    result = choose([by_prefix, by_root], write(tmp_path, "mods.xml", MODS_PLAIN))

    assert result.importer.name == "xml-root"


def test_a_longer_prefix_beats_a_shorter_one(tmp_path: Path) -> None:
    short = StubImporter(
        name="short",
        extensions=(".xml",),
        signatures=(Signature(kind="prefix", value="<mods"),),
    )
    long = StubImporter(
        name="long",
        extensions=(".xml",),
        signatures=(Signature(kind="prefix", value="<mods "),),
    )

    result = choose([short, long], write(tmp_path, "mods.xml", MODS_PLAIN))

    assert result.importer.name == "long"


@pytest.mark.parametrize(
    ("kind", "value"),
    [("prefix", "<mods"), ("xml-root", "mods")],
)
def test_a_signature_beats_a_regex_whatever_the_priorities(
    tmp_path: Path, kind: str, value: str
) -> None:
    by_signature = StubImporter(
        name="signature",
        extensions=(".xml",),
        signatures=(Signature(kind=kind, value=value),),
        priority=100,
    )
    by_regex = StubImporter(
        name="regex",
        extensions=(".xml",),
        signatures=(Signature(kind="regex", value=r"<\s*mods\b"),),
        priority=-100,
    )

    result = choose([by_regex, by_signature], write(tmp_path, "mods.xml", MODS_PLAIN))

    assert result.importer.name == "signature"


def test_lower_priority_breaks_a_tie(tmp_path: Path) -> None:
    relaxed = StubImporter(
        name="relaxed",
        extensions=(".xml",),
        signatures=(Signature(kind="prefix", value="<mods"),),
        priority=5,
    )
    eager = StubImporter(
        name="eager",
        extensions=(".xml",),
        signatures=(Signature(kind="prefix", value="<mods"),),
        priority=1,
    )

    result = choose([relaxed, eager], write(tmp_path, "mods.xml", MODS_PLAIN))

    assert result.importer.name == "eager"


def test_the_importer_name_breaks_a_remaining_tie(tmp_path: Path) -> None:
    zeta = StubImporter(
        name="zeta",
        extensions=(".xml",),
        signatures=(Signature(kind="prefix", value="<mods"),),
    )
    alpha = StubImporter(
        name="alpha",
        extensions=(".xml",),
        signatures=(Signature(kind="prefix", value="<mods"),),
    )

    result = choose([zeta, alpha], write(tmp_path, "mods.xml", MODS_PLAIN))

    assert result.importer.name == "alpha"


# --- what the caller is told -------------------------------------------------


def test_the_runner_up_is_named_in_the_import_report(tmp_path: Path) -> None:
    alpha = StubImporter(
        name="alpha",
        extensions=(".xml",),
        title="Alpha record",
        signatures=(Signature(kind="prefix", value="<mods"),),
    )
    beta = StubImporter(
        name="beta",
        extensions=(".xml",),
        title="Beta record",
        signatures=(Signature(kind="prefix", value="<mods"),),
    )
    manager = manager_with(tmp_path, alpha, beta)

    report = manager.import_from(write(tmp_path, "mods.xml", MODS_PLAIN))

    assert report.warnings == ["mods.xml: also matched by beta"]
    assert [reference.citation_key for reference in manager.find("Alpha record")] == ["alpha"]


def test_no_signature_match_names_the_candidates_that_were_tried(tmp_path: Path) -> None:
    candidates = [
        StubImporter(
            name="mods",
            extensions=(".xml",),
            signatures=(Signature(kind="xml-root", value="mods"),),
        ),
        StubImporter(
            name="endnote",
            extensions=(".xml",),
            signatures=(Signature(kind="xml-root", value="endnote"),),
        ),
    ]

    with pytest.raises(ValueError) as raised:
        choose(candidates, write(tmp_path, "refs.xml", "<ris><record/></ris>"))

    message = str(raised.value)
    assert "mods" in message
    assert "endnote" in message


def test_an_unclaimed_suffix_lists_the_known_extensions(tmp_path: Path) -> None:
    bibtex = StubImporter(
        name="bibtex",
        extensions=(".bib",),
        signatures=(Signature(kind="prefix", value="@article"),),
    )

    with pytest.raises(ValueError) as raised:
        choose([bibtex], tmp_path / "refs.ris")

    message = str(raised.value)
    assert ".ris" in message
    assert ".bib" in message


# --- the cheap and the unchanged paths --------------------------------------


def test_a_unique_extension_is_chosen_without_reading_the_head(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(path: Path) -> str:
        raise AssertionError("a unique extension must not read the file")

    monkeypatch.setattr(selection, "_read_head", refuse)
    only = StubImporter(
        name="only",
        extensions=(".bib",),
        signatures=(Signature(kind="prefix", value="@article"),),
    )

    result = choose([only], tmp_path / "refs.bib")

    assert result == Selection(importer=only)


def test_an_importer_without_signatures_reads_its_unique_extension(tmp_path: Path) -> None:
    manager = manager_with(tmp_path, PlainImporter())

    report = manager.import_from(write(tmp_path, "refs.bib", "@article{plain, title={Plain}}"))

    assert report.warnings == []
    assert [reference.citation_key for reference in manager.find("Plain")] == ["plain"]
