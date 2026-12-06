"""Choosing which importer reads one file, and saying what that choice cost."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..ports import Importer

#: The signature kinds. A fourth kind is a deliberate decision, not an extension.
KINDS = frozenset({"prefix", "regex", "xml-root"})

#: How much of a file is read when a suffix is contested.
HEAD_BYTES = 8192

_KIND_ORDER = {"xml-root": 0, "prefix": 1, "regex": 2}

_XML_LEADING = re.compile(r"^(?:\ufeff|\s)+")
_XML_DECLARATION = re.compile(r"<\?.*?\?>", re.DOTALL)
_XML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_XML_DOCTYPE = re.compile(r"<!DOCTYPE[^>]*>", re.DOTALL | re.IGNORECASE)
_XML_ELEMENT = re.compile(r"<\s*([A-Za-z_][\w.:-]*)")


@dataclass(frozen=True, kw_only=True)
class Signature:
    """What an importer says its format looks like at the start of a file.

    A signature is data, not code: selection matches it without running the plugin.

    Attributes
    ----------
    kind : str
        ``"prefix"`` for a literal at the start of the decoded head, ``"regex"`` for a
        pattern matched at the start (``(?m)`` makes ``^`` a line start), or
        ``"xml-root"`` for the first element's name after declaration and comments.
    value : str
        The literal, the pattern or the element name. An XML root's namespace prefix is
        stripped before comparison.
    """

    kind: str
    value: str

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(
                f"unknown signature kind {self.kind!r}: use one of {', '.join(sorted(KINDS))}"
            )


@dataclass(frozen=True, kw_only=True)
class Selection:
    """The importer a file selected, and what the choice had to say.

    Attributes
    ----------
    importer : Importer
        The plugin that will read the file.
    warnings : tuple of str
        Notes for the import report, such as the runner-up when two importers matched or a
        heuristic that raised. Empty when the choice was uncontested and every heuristic
        answered.
    """

    importer: Importer
    warnings: tuple[str, ...] = ()


def choose(importers: Sequence[Importer], path: Path) -> Selection:
    """Choose the importer that reads one file.

    A suffix narrows the field. Exactly one claimant is taken without opening the file; a
    contested suffix reads at most :data:`HEAD_BYTES`, ranks the declared signatures and,
    only when none matched, asks the claimants' heuristics.

    Parameters
    ----------
    importers : sequence of Importer
        Every installed importer, in registry order. Order does not decide the winner.
    path : pathlib.Path
        The file to select for. It needs to exist only when the suffix is contested.

    Returns
    -------
    Selection
        The winner and any note worth reporting, such as a runner-up or a heuristic that
        raised.

    Raises
    ------
    ValueError
        If no importer claims the suffix (the message lists the known extensions, and the
        file is not opened), or if neither a signature nor a heuristic recognises the file
        (the message names the candidates, shows the first bytes in hex and points at the
        ``fmt=`` argument).
    """
    source = Path(path)
    suffix = source.suffix.lower()
    candidates = [
        importer
        for importer in importers
        if suffix in {extension.lower() for extension in importer.extensions}
    ]
    if not candidates:
        known = sorted(
            {extension.lower() for importer in importers for extension in importer.extensions}
        )
        raise ValueError(
            f"no importer for {suffix!r}: known extensions are {', '.join(known) or 'none'}"
        )
    if len(candidates) == 1:
        return Selection(importer=candidates[0])

    head = _read_head(source)
    notes: list[str] = []
    matches = _ranked(candidates, head)
    if not matches:
        matches, notes = _sniffed(candidates, head, source)
    if not matches:
        names = ", ".join(importer.name for importer in candidates)
        preview = _hex_preview(source)
        raise ValueError(
            f"no importer recognised {source.name}: tried {names}; "
            f"first bytes (hex): {preview}; pass fmt=<importer> to choose one"
        )

    if len(matches) > 1:
        notes.append(f"{source.name}: also matched by {matches[1].name}")
    return Selection(importer=matches[0], warnings=tuple(notes))


def _sniffed(
    candidates: Sequence[Importer], head: str, source: Path
) -> tuple[list[Importer], list[str]]:
    matched: list[Importer] = []
    notes: list[str] = []
    for importer in candidates:
        sniff = getattr(importer, "sniff", None)
        if not callable(sniff):
            continue
        try:
            verdict = sniff(head)
        except Exception as error:  # noqa: BLE001 - plugin code must not fail an import
            notes.append(f"{source.name}: {importer.name} sniff failed: {error}")
            continue
        if verdict:
            matched.append(importer)
    matched.sort(key=_precedence)
    return matched, notes


def _ranked(candidates: Sequence[Importer], head: str) -> list[Importer]:
    ranked: list[tuple[tuple[int, int, int, str], Importer]] = []
    for importer in candidates:
        rank = _best_rank(importer, head)
        if rank is not None:
            ranked.append((rank, importer))
    ranked.sort(key=lambda entry: entry[0])
    return [importer for _, importer in ranked]


def _best_rank(importer: Importer, head: str) -> tuple[int, int, int, str] | None:
    best: tuple[int, int, int, str] | None = None
    for signature in getattr(importer, "signatures", ()):
        if not _matches(signature, head):
            continue
        rank = _rank(importer, signature)
        if best is None or rank < best:
            best = rank
    return best


def _rank(importer: Importer, signature: Signature) -> tuple[int, int, int, str]:
    length = -len(signature.value) if signature.kind == "prefix" else 0
    return (_KIND_ORDER[signature.kind], length, *_precedence(importer))


def _precedence(importer: Importer) -> tuple[int, str]:
    return (int(getattr(importer, "priority", 0)), importer.name)


def _matches(signature: Signature, head: str) -> bool:
    if signature.kind == "prefix":
        return head.startswith(signature.value)
    if signature.kind == "regex":
        return re.compile(signature.value).match(head) is not None
    return _xml_root(head) == signature.value


def _xml_root(head: str) -> str | None:
    text = _XML_LEADING.sub("", head)
    while True:
        for noise in (_XML_DECLARATION, _XML_COMMENT, _XML_DOCTYPE):
            match = noise.match(text)
            if match is not None:
                text = _XML_LEADING.sub("", text[match.end() :])
                break
        else:
            break
    element = _XML_ELEMENT.match(text)
    if element is None:
        return None
    return element.group(1).rsplit(":", 1)[-1]


def _hex_preview(path: Path, limit: int = 64) -> str:
    """Return the first ``limit`` bytes of a file as space-separated hexadecimal.

    The failure path reads the raw bytes separately from the decoded head, so a binary
    file and a text file in the wrong encoding cannot be mistaken for one another.

    Parameters
    ----------
    path : pathlib.Path
        The file whose head is shown.
    limit : int, optional
        How many bytes to include. Defaults to 64.

    Returns
    -------
    str
        Two-digit lowercase hex groups separated by spaces; empty for an empty file.
    """
    with path.open("rb") as handle:
        return handle.read(limit).hex(" ")


def _read_head(path: Path) -> str:
    """Return the first :data:`HEAD_BYTES` of a file as text, bad bytes replaced.

    Temporary: ticket #18 replaces this with the shared decoder that knows UTF-16 and
    Windows-1252. Until then UTF-8 with replacement is the only guess.
    """
    with path.open("rb") as handle:
        return handle.read(HEAD_BYTES).decode("utf-8", errors="replace")
