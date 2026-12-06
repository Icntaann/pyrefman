"""Reading the head of a file in whatever encoding it was written.

A signature is matched against decoded text, so the decoder has to turn the first kilobytes
of an old UTF-16 export and a modern UTF-8 file into the same text. It never raises: a file
cut inside a character, an empty file and a PDF all decode to *something*.
"""

from __future__ import annotations

import codecs
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest

from pyrefman import ReferenceManager
from pyrefman.core.encoding import decode_head, read_head
from pyrefman.core.importing import ImportedEntry
from pyrefman.core.selection import Signature
from pyrefman.plugins import Registry

TEXT = "<mods>Grüße</mods>"

#: Byte literals and the text each must decode to. The expected text is written by hand,
#: not produced by the same call the decoder makes, so the table can disagree with the code.
CASES = {
    "utf-8": (TEXT.encode("utf-8"), TEXT),
    "utf-8 with mark": (codecs.BOM_UTF8 + TEXT.encode("utf-8"), TEXT),
    "utf-16 le with mark": (codecs.BOM_UTF16_LE + TEXT.encode("utf-16-le"), TEXT),
    "utf-16 be with mark": (codecs.BOM_UTF16_BE + TEXT.encode("utf-16-be"), TEXT),
    "utf-16 le without mark": (TEXT.encode("utf-16-le"), TEXT),
    "utf-16 be without mark": (TEXT.encode("utf-16-be"), TEXT),
    "windows-1252": (TEXT.encode("cp1252"), TEXT),
    "cut inside a character": (b"<mods>Gr\xc3", "<mods>GrÃ"),
    "binary pdf": (
        b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n1 0 obj\n",
        "%PDF-1.7\n%âãÏÓ\n1 0 obj\n",
    ),
    "empty": (b"", ""),
}


@pytest.mark.parametrize(("data", "expected"), CASES.values(), ids=CASES.keys())
def test_decode_head_reads_the_bytes_as_the_encoding_says(data: bytes, expected: str) -> None:
    assert decode_head(data) == expected


def test_read_head_stops_at_eight_kib(tmp_path: Path) -> None:
    path = tmp_path / "long.txt"
    path.write_bytes(b"a" * 9000)

    assert len(read_head(path)) == 8192


@dataclass
class StubImporter:
    """An importer that claims one literal prefix and ignores the file."""

    name: str
    extensions: tuple[str, ...]
    title: str
    signatures: tuple[Signature, ...] = ()

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        entry = ImportedEntry(key=self.name, type="article", fields={"title": self.title})
        return [entry], []


#: Ways to write the same text. Every one must decode to the same characters.
ENCODINGS = {
    "utf-8": lambda text: text.encode("utf-8"),
    "utf-8 with mark": lambda text: codecs.BOM_UTF8 + text.encode("utf-8"),
    "utf-16 le with mark": lambda text: codecs.BOM_UTF16_LE + text.encode("utf-16-le"),
    "utf-16 le without mark": lambda text: text.encode("utf-16-le"),
    "utf-16 be without mark": lambda text: text.encode("utf-16-be"),
    "windows-1252": lambda text: text.encode("cp1252"),
}


@pytest.mark.parametrize("encode", ENCODINGS.values(), ids=ENCODINGS.keys())
def test_a_file_in_another_encoding_selects_the_same_importer(
    tmp_path: Path, encode: Callable[[str], bytes]
) -> None:
    mods = StubImporter(
        name="mods",
        extensions=(".xml",),
        title="MODS record",
        signatures=(Signature(kind="prefix", value="<mods"),),
    )
    endnote = StubImporter(
        name="endnote",
        extensions=(".xml",),
        title="EndNote record",
        signatures=(Signature(kind="prefix", value="<endnote"),),
    )
    registry = Registry()
    registry.register("importers", mods)
    registry.register("importers", endnote)
    manager = ReferenceManager(tmp_path / "library", registry=registry)
    path = tmp_path / "refs.xml"
    path.write_bytes(encode("<mods>Grüße</mods>"))

    manager.import_from(path)

    assert [reference.citation_key for reference in manager.find("MODS record")] == ["mods"]
