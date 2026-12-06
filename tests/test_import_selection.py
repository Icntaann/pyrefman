"""Which importer reads a file, and what the caller is told about the choice.

Several plugins may claim one suffix. The file's content decides between them, a fixed
ranking decides between the matching claims, and a second claimant is never chosen in
silence: it becomes a note on the import report.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest
from support import LegacyImporter, StubImporter, manager_with, write

from pyrefman.core import selection
from pyrefman.core.selection import Selection, Signature, choose

MODS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<!-- exported by an older tool -->
<mods xmlns="http://www.loc.gov/mods/v3" version="3.7">
  <titleInfo><title>On Widgets</title></titleInfo>
</mods>
"""

#: A head whose first byte is the element, for the literal-prefix kind.
MODS_PLAIN = '<mods xmlns="http://www.loc.gov/mods/v3"><titleInfo/></mods>\n'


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


# --- the regex kind ----------------------------------------------------------


def test_a_multiline_regex_matches_a_later_line_start(tmp_path: Path) -> None:
    multiline = StubImporter(
        name="multiline",
        extensions=(".xml",),
        signatures=(Signature(kind="regex", value=r"(?m)^ISI"),),
    )
    other = StubImporter(
        name="other",
        extensions=(".xml",),
        signatures=(Signature(kind="prefix", value="<endnote"),),
    )

    result = choose([multiline, other], write(tmp_path, "refs.xml", "<ris>\nISI export\n"))

    assert result.importer.name == "multiline"


def test_an_unanchored_regex_does_not_match_a_later_line(tmp_path: Path) -> None:
    loose = StubImporter(
        name="loose",
        extensions=(".xml",),
        signatures=(Signature(kind="regex", value="ISI"),),
    )
    other = StubImporter(
        name="other",
        extensions=(".xml",),
        signatures=(Signature(kind="regex", value=r"^<endnote"),),
    )

    with pytest.raises(ValueError) as raised:
        choose([loose, other], write(tmp_path, "refs.xml", "intro\nISI export\n"))

    assert "tried loose, other" in str(raised.value)


def test_a_malformed_regex_is_ignored_and_another_candidate_wins(tmp_path: Path) -> None:
    broken = StubImporter(
        name="broken",
        extensions=(".xml",),
        signatures=(Signature(kind="regex", value="("),),
    )
    working = StubImporter(
        name="working",
        extensions=(".xml",),
        signatures=(Signature(kind="prefix", value="<mods"),),
    )

    result = choose([broken, working], write(tmp_path, "refs.xml", MODS_PLAIN))

    assert result.importer.name == "working"
    assert result.warnings == ()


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


@pytest.mark.parametrize("body", ["", " \n"])
def test_an_empty_file_under_a_contested_suffix_is_skipped(tmp_path: Path, body: str) -> None:
    first = StubImporter(name="alpha", extensions=(".txt",), title="From alpha")
    second = StubImporter(name="beta", extensions=(".txt",), title="From beta")
    manager = manager_with(tmp_path, first, second)
    source = write(tmp_path, "in.txt", body)

    report = manager.import_from(source)

    assert report.skipped == [str(source)]
    assert report.total == 0
    assert report.warnings == ["in.txt: empty file under a contested suffix; skipped"]
    assert first.loads == []
    assert second.loads == []


def test_an_empty_file_under_a_unique_suffix_is_skipped_after_load(tmp_path: Path) -> None:
    only = StubImporter(name="only", extensions=(".txt",), entries=[])
    manager = manager_with(tmp_path, only)
    source = write(tmp_path, "in.txt", "")

    report = manager.import_from(source)

    assert report.skipped == [str(source)]
    assert report.total == 0
    assert only.loads == [source]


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


# --- the cheap and the unchanged paths --------------------------------------


def test_a_unique_extension_is_chosen_without_reading_the_head(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(path: Path) -> str:
        raise AssertionError("a unique extension must not read the file")

    monkeypatch.setattr(selection, "read_head", refuse)
    only = StubImporter(
        name="only",
        extensions=(".bib",),
        signatures=(Signature(kind="prefix", value="@article"),),
    )

    result = choose([only], tmp_path / "refs.bib")

    assert result == Selection(importer=only)


def test_an_importer_without_signatures_reads_its_unique_extension(tmp_path: Path) -> None:
    manager = manager_with(tmp_path, LegacyImporter())

    report = manager.import_from(write(tmp_path, "refs.bib", "@article{plain, title={Plain}}"))

    assert report.warnings == []
    assert [reference.citation_key for reference in manager.find("Plain")] == ["plain"]
