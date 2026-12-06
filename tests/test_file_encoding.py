"""Reading a whole file in whatever encoding it was written.

An importer reads files from tools that chose UTF-8, a byte-order mark, UTF-16 or
Windows-1252. The whole-file reader applies the same policy as the head decoder, and it
never raises: bad bytes become replacement characters instead of ending an import.
"""

from __future__ import annotations

import codecs
from pathlib import Path

import pytest

from pyrefman.core.encoding import read_text

TEXT = "@article{k2020,\n  title = {Grüße},\n  year = {2020}\n}\n"

#: Byte literals and the whole text each must decode to. The expected text is written by
#: hand, not produced by the same call the reader makes, so the table can disagree with it.
CASES = {
    "utf-8": (TEXT.encode("utf-8"), TEXT),
    "utf-8 with mark": (codecs.BOM_UTF8 + TEXT.encode("utf-8"), TEXT),
    "utf-16 le with mark": (codecs.BOM_UTF16_LE + TEXT.encode("utf-16-le"), TEXT),
    "utf-16 be with mark": (codecs.BOM_UTF16_BE + TEXT.encode("utf-16-be"), TEXT),
    "utf-16 le without mark": (TEXT.encode("utf-16-le"), TEXT),
    "utf-16 be without mark": (TEXT.encode("utf-16-be"), TEXT),
    "windows-1252": (TEXT.encode("cp1252"), TEXT),
}


@pytest.mark.parametrize(("data", "expected"), CASES.values(), ids=CASES.keys())
def test_read_text_decodes_the_whole_file(tmp_path: Path, data: bytes, expected: str) -> None:
    path = tmp_path / "references.bib"
    path.write_bytes(data)

    assert read_text(path) == expected


def test_read_text_reads_past_the_head_limit(tmp_path: Path) -> None:
    """The head reader samples 8 KiB; the whole-file reader must not stop there."""
    path = tmp_path / "long.bib"
    path.write_bytes(b"a" * 9000)

    assert len(read_text(path)) == 9000


def test_read_text_replaces_bytes_no_encoding_defines(tmp_path: Path) -> None:
    path = tmp_path / "broken.bib"
    path.write_bytes(b"@article{k, title = {A\x81B}}\n")

    assert read_text(path) == "@article{k, title = {A\ufffdB}}\n"


def test_read_text_keeps_a_file_cut_inside_a_character(tmp_path: Path) -> None:
    path = tmp_path / "cut.bib"
    path.write_bytes(b"<mods>Gr\xc3")

    assert read_text(path) == "<mods>GrÃ"


def test_read_text_reads_an_empty_file_as_empty_text(tmp_path: Path) -> None:
    path = tmp_path / "empty.bib"
    path.write_bytes(b"")

    assert read_text(path) == ""
