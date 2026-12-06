"""What the caller learns when no importer can take a file.

Two dead ends, told apart. A suffix nobody claims says which extensions the library
knows and does not open the file at all. A contested suffix whose content no claimant
recognises names every claimant, shows the first bytes in hex — a PDF and a text file
are then plainly different — and points at the explicit ``fmt=`` argument.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from support import paper

from pyrefman.core.selection import Signature, choose


class StubImporter:
    """An importer that declares only what selection reads: name, suffix, signatures."""

    def __init__(self, name: str, suffix: str, *signatures: Signature) -> None:
        self.name = name
        self.extensions = (suffix,)
        self.signatures = signatures

    def load(self, path: Path) -> tuple[list[object], list[str]]:
        return [], []


def xml_claimants() -> list[StubImporter]:
    """Two importers that both claim ``.xml`` but neither matches ``<ris>``."""
    return [
        StubImporter("mods", ".xml", Signature(kind="xml-root", value="mods")),
        StubImporter("endnote", ".xml", Signature(kind="xml-root", value="endnote")),
    ]


def refusal(importers: list[StubImporter], source: Path) -> str:
    """Run ``choose`` and return the message of the ``ValueError`` it raises."""
    with pytest.raises(ValueError) as raised:
        choose(importers, source)
    return str(raised.value)


# --- a file no claimant recognises -------------------------------------------


def test_an_unrecognised_file_names_every_candidate_that_was_tried(tmp_path: Path) -> None:
    source = paper(tmp_path, "refs.xml", body=b"<ris><record/></ris>")

    message = refusal(xml_claimants(), source)

    assert "tried mods, endnote" in message


def test_an_unrecognised_file_shows_the_first_bytes_in_hex(tmp_path: Path) -> None:
    source = paper(tmp_path, "refs.xml", body=b"%PDF-1.4\n")

    message = refusal(xml_claimants(), source)

    assert "25 50 44 46 2d 31 2e 34" in message


def test_a_pdf_head_is_hexed_differently_from_a_text_head(tmp_path: Path) -> None:
    pdf = refusal(xml_claimants(), paper(tmp_path, "pdf.xml", body=b"%PDF-1.4\n"))
    text = refusal(xml_claimants(), paper(tmp_path, "text.xml", body=b"@article{key,\n"))

    assert "25 50 44 46" in pdf
    assert "40 61 72 74 69 63 6c 65" in text


def test_an_unrecognised_file_points_at_the_explicit_fmt_argument(tmp_path: Path) -> None:
    source = paper(tmp_path, "refs.xml", body=b"<ris><record/></ris>")

    message = refusal(xml_claimants(), source)

    assert "fmt=" in message


# --- a suffix nobody claims --------------------------------------------------


def test_an_unclaimed_suffix_lists_the_known_extensions(tmp_path: Path) -> None:
    bibtex = StubImporter("bibtex", ".bib", Signature(kind="prefix", value="@article"))

    message = refusal([bibtex], tmp_path / "refs.ris")

    assert message == "no importer for '.ris': known extensions are .bib"


def test_an_unclaimed_suffix_does_not_read_the_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(path: Path, *args: object, **kwargs: object) -> object:
        raise AssertionError("the unclaimed-suffix path must not read the file")

    monkeypatch.setattr(Path, "open", refuse)
    bibtex = StubImporter("bibtex", ".bib", Signature(kind="prefix", value="@article"))

    message = refusal([bibtex], tmp_path / "refs.ris")

    assert ".bib" in message
