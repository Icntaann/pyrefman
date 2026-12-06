"""The library as a table, for a spreadsheet to open and sort.

Export only: reading a spreadsheet back needs a column mapping, which is a feature of its
own. The columns are fixed so a report built on them keeps working from one export to the
next, and quoting follows RFC 4180 so a comma, a quote or a newline inside a title cannot
break the table.
"""

from __future__ import annotations

import csv
from pathlib import Path

from pyrefman.core.model import Reference

#: The columns, in the order they are written. Fixed so a report built on them keeps working.
COLUMNS = (
    "citation-key",
    "type",
    "title",
    "author",
    "year",
    "container-title",
    "publisher",
    "volume",
    "issue",
    "page",
    "DOI",
    "URL",
    "id",
)


class CsvExporter:
    """Writes references as a CSV table with a fixed, English header.

    Attributes
    ----------
    name : str
        ``"csv"``, the format name ``export_to`` asks for.
    extensions : tuple of str
        ``(".csv",)``.
    """

    name = "csv"
    extensions: tuple[str, ...] = (".csv",)

    def write(self, references: list[Reference], path: Path) -> Path:
        """Write references to a CSV file, one row per record.

        Parameters
        ----------
        references : list of Reference
            The records to write, in the order given.
        path : pathlib.Path
            The file to write. Overwritten if it exists; UTF-8 with RFC 4180 quoting.

        Returns
        -------
        pathlib.Path
            The file that was written, so a caller can chain or assert on it.
        """
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(COLUMNS)
            for reference in references:
                writer.writerow(_row(reference))
        return path


def _row(reference: Reference) -> list[str]:
    """One reference as cells, in :data:`COLUMNS` order."""
    return [
        reference.citation_key,
        reference.type,
        reference.title,
        _author_cell(reference),
        reference.year,
        _text(reference, "container-title"),
        _text(reference, "publisher"),
        _text(reference, "volume"),
        _text(reference, "issue"),
        _text(reference, "page"),
        _text(reference, "DOI"),
        _text(reference, "URL"),
        reference.id,
    ]


def _text(reference: Reference, name: str) -> str:
    """A string field as a cell, empty when the record does not carry one."""
    value = reference.fields.get(name)
    return "" if value is None else str(value)


def _author_cell(reference: Reference) -> str:
    """Every author in one cell, ``family, given`` and joined with ``; ``."""
    names = reference.fields.get("author")
    if not isinstance(names, list):
        return ""
    parts: list[str] = []
    for name in names:
        if not isinstance(name, dict):
            continue
        family = str(name.get("family") or "")
        given = str(name.get("given") or "")
        if family:
            parts.append(f"{family}, {given}" if given else family)
        elif name.get("literal"):
            parts.append(str(name["literal"]))
    return "; ".join(parts)
