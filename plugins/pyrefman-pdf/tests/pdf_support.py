"""PDF fixtures with a text layer, and the identifier kinds the text scan needs.

The kinds are stubs built to the same public rules their owners follow, so this suite
proves the importer finds identifiers through ``find_identifiers`` rather than a pattern
of its own.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pypdf
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from pyrefman.core.resolution import IdentifierKind

DOI = re.compile(r"(?:doi:)?10\.\d{4,9}/\S+", re.IGNORECASE)
ARXIV = re.compile(r"(?:arxiv:)?\d{4}\.\d{4,5}(?:v\d+)?", re.IGNORECASE)
ISBN = re.compile(
    r"(?<!\d)(?:isbn[\s:]*)?"
    r"(?:97[89](?:[\s-]?\d){10}|(?:[\dXx][\s-]?){9}[\dXx])"
    r"(?!\d)",
    re.IGNORECASE,
)


def make_pdf(
    tmp_path: Path,
    name: str = "paper.pdf",
    xmp: bytes | None = None,
    docinfo: dict[str, str] | None = None,
    text: list[list[str]] | None = None,
) -> Path:
    """Write a PDF whose pages carry selectable text.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Directory to write into.
    name : str, default: "paper.pdf"
        File name.
    xmp : bytes, optional
        XMP packet for the document metadata.
    docinfo : dict, optional
        Entries for the document information dictionary.
    text : list of list of str, optional
        One list of lines per page. ``None`` writes a single blank page, which has no
        text layer at all.
    """
    writer = pypdf.PdfWriter()
    if text is None:
        writer.add_blank_page(width=612, height=792)
    else:
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
                NameObject("/Encoding"): NameObject("/WinAnsiEncoding"),
            }
        )
        font_ref = writer._add_object(font)
        for lines in text:
            page = writer.add_blank_page(width=612, height=792)
            page[NameObject("/Resources")] = DictionaryObject(
                {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})}
            )
            stream = DecodedStreamObject()
            stream.set_data(_content(lines))
            page[NameObject("/Contents")] = writer._add_object(stream)
    if docinfo:
        writer.add_metadata(docinfo)
    if xmp is not None:
        stream = DecodedStreamObject()
        stream.set_data(xmp)
        writer._root_object[NameObject("/Metadata")] = writer._add_object(stream)
    path = tmp_path / name
    with path.open("wb") as handle:
        writer.write(handle)
    return path


def _content(lines: list[str]) -> bytes:
    parts = ["BT", "/F1 12 Tf", "14 TL", "72 700 Td"]
    for line in lines:
        escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        parts.append(f"({escaped}) Tj T*")
    parts.append("ET")
    return "\n".join(parts).encode("latin-1", "replace")


def doi_kind() -> IdentifierKind:
    """A DOI kind: ``doi:10.1234/x`` and the bare form, prefix stripped."""
    return IdentifierKind(
        scheme="doi", patterns=(DOI,), validate=lambda candidate: candidate.split(":", 1)[-1]
    )


def arxiv_kind() -> IdentifierKind:
    """An arXiv kind: a prefixed or bare new-style id, version stripped."""

    def canonical(candidate: str) -> str:
        bare = re.sub(r"^arxiv:", "", candidate.strip(), flags=re.IGNORECASE)
        return re.sub(r"v\d+$", "", bare, flags=re.IGNORECASE)

    return IdentifierKind(scheme="arxiv", patterns=(ARXIV,), validate=canonical)


def isbn_kind() -> IdentifierKind:
    """An ISBN kind: ten or thirteen digits, 978/979 and the check digit required."""
    return IdentifierKind(scheme="isbn", patterns=(ISBN,), validate=_canonical_isbn)


def _canonical_isbn(candidate: str) -> str | None:
    value = re.sub(r"^isbn[\s:]*", "", candidate.strip(), flags=re.IGNORECASE)
    value = re.sub(r"[\s-]", "", value).upper()
    if len(value) == 10:
        return _isbn13_from_10(value)
    if len(value) == 13:
        return value if value[:3] in {"978", "979"} and _valid_13(value) else None
    return None


def _valid_13(value: str) -> bool:
    if not value.isdigit():
        return False
    total = sum(int(digit) * (1 if index % 2 == 0 else 3) for index, digit in enumerate(value))
    return total % 10 == 0


def _isbn13_from_10(value: str) -> str | None:
    if not (value[:9].isdigit() and (value[9].isdigit() or value[9] == "X")):
        return None
    total = sum(
        (10 - index) * (10 if character == "X" else int(character))
        for index, character in enumerate(value)
    )
    if total % 11 != 0:
        return None
    payload = "978" + value[:9]
    check = (10 - sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(payload)) % 10) % 10
    return payload + str(check)


class StubResolver:
    """Answers one scheme with fixed fields and remembers every value it was asked."""

    def __init__(
        self,
        name: str,
        scheme: str,
        fields: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> None:
        self.name = name
        self.schemes: tuple[str, ...] = (scheme,)
        self.fields = fields or {}
        self.error = error
        self.seen: list[str] = []

    def resolve(self, identifier: str) -> tuple[dict[str, Any] | None, str | None]:
        self.seen.append(identifier)
        if self.error is not None:
            return None, self.error
        return dict(self.fields), None
