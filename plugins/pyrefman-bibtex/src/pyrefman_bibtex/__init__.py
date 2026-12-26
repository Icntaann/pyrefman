"""The BibTeX/BibLaTeX importer and the BibLaTeX exporter, built on ``bibtexparser``."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from bibtexparser.entrypoint import parse_string, write_string
from bibtexparser.library import Library
from bibtexparser.model import Entry, Field

from pyrefman.core.encoding import read_text
from pyrefman.core.importing import ImportedEntry
from pyrefman.core.model import Reference

from .mapping import (
    CSL_TO_BIBTEX,
    CSL_TO_BIBTEX_FIELD,
    JOURNAL_TYPES,
    to_csl,
)

#: CSL fields in the field table that the exporter writes itself, because their shape is
#: not a plain string. ``issued`` and ``accessed`` never reach that loop either; the
#: exporter formats them as dates.
_STRUCTURED = frozenset({"title", "author", "editor", "container-title"})


class BibTeXImporter:
    """Reads a ``.bib`` file and hands the core CSL-shaped entries.

    The file is decoded by :func:`pyrefman.core.encoding.read_text`, so whatever encoding the
    tool that wrote it used is read the way every other format reads it. A block that does
    not parse is reported by its line number and skipped, so one broken entry does not cost
    the rest of the file.

    Attributes
    ----------
    name : str
        ``"bibtex"``, recorded as the provenance origin of every field it produces.
    extensions : tuple of str
        ``(".bib",)``.
    """

    name = "bibtex"
    extensions: tuple[str, ...] = (".bib",)

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        """Read one ``.bib`` file.

        Parameters
        ----------
        path : pathlib.Path
            The file to read. Opened read-only, in whatever encoding it carries.

        Returns
        -------
        entries : list of ImportedEntry
            One per parsed entry, in file order.
        warnings : list of str
            One line per block that failed to parse, prefixed with its line number.
        """
        return entries_from_text(read_text(path))


def entries_from_text(text: str) -> tuple[list[ImportedEntry], list[str]]:
    """Parse BibTeX that is already text, whether from a file or a response body.

    An importer has a path; a resolver has whatever a service sent back. The format work
    is the same, so it lives here and both call it.

    Parameters
    ----------
    text : str
        The whole file, already decoded.

    Returns
    -------
    entries : list of ImportedEntry
        One per parsed entry, in the order the file lists them.
    warnings : list of str
        One line per block that failed to parse, prefixed with its line number.
    """
    library = parse_string(text)
    warnings = [f"line {block.start_line}: {block.error}" for block in library.failed_blocks]

    entries = []
    for entry in library.entries:
        fields = {field.key: str(field.value) for field in entry.fields}
        csl_type, csl_fields, entry_warnings = to_csl(fields, entry.entry_type)
        entries.append(
            ImportedEntry(
                key=entry.key,
                type=csl_type,
                fields=csl_fields,
                warnings=tuple(f"{entry.key}: {warning}" for warning in entry_warnings),
            )
        )
    return entries, warnings


class BibTeXExporter:
    """Writes references as BibLaTeX, keeping each reference's current citation key.

    The dialect is BibLaTeX: ``@online``, ``@software``, ``@report`` and ``@thesis``
    keep their names, a journal container is a ``journaltitle``, a publisher place is a
    ``location``, and the issued and accessed dates are written as ``date`` and
    ``urldate``. A CSL type with no BibLaTeX name is written as ``@misc`` rather than
    dropped: the entry is still worth exporting, and the reader will see the fields.

    Attributes
    ----------
    name : str
        ``"bibtex"``, the name this exporter answers to.
    extensions : tuple of str
        ``(".bib",)``.
    """

    name = "bibtex"
    extensions: tuple[str, ...] = (".bib",)

    def write(self, references: list[Reference], path: Path) -> Path:
        """Write references to a ``.bib`` file.

        Parameters
        ----------
        references : list of Reference
            The records to export, written in the order given.
        path : pathlib.Path
            The file to write. Overwritten if it exists.

        Returns
        -------
        pathlib.Path
            The path that was written, so a caller can chain or assert on it.
        """
        library = Library()
        for reference in references:
            library.add(
                Entry(self._entry_type(reference), reference.citation_key, self._fields(reference))
            )
        path.write_text(write_string(library), encoding="utf-8")
        return path

    def _entry_type(self, reference: Reference) -> str:
        return CSL_TO_BIBTEX.get(reference.type, "misc")

    def _fields(self, reference: Reference) -> list[Field]:
        fields: list[Field] = []
        if reference.title:
            fields.append(Field("title", reference.title))

        container = reference.fields.get("container-title")
        if isinstance(container, str):
            # A journal names its container differently from a chapter.
            name = "journaltitle" if reference.type in JOURNAL_TYPES else "booktitle"
            fields.append(Field(name, container))

        for field, name in (("issued", "date"), ("accessed", "urldate")):
            value = _date_text(reference.fields.get(field))
            if value:
                fields.append(Field(name, value))

        for name, value in reference.fields.items():
            if name in _STRUCTURED:
                continue
            target = CSL_TO_BIBTEX_FIELD.get(name)
            if target is not None and isinstance(value, str):
                fields.append(Field(target, value))

        for role in ("author", "editor"):
            names = reference.fields.get(role)
            if isinstance(names, list) and names:
                fields.append(Field(role, _people_text(names)))

        return fields


def _date_text(value: Any) -> str:
    """A CSL date object as the string BibLaTeX writes in ``date`` or ``urldate``.

    The precision the record has is the precision written: ``[[2020]]`` becomes
    ``2020``, ``[[2020, 5]]`` becomes ``2020-05`` and ``[[2020, 5, 1]]`` becomes
    ``2020-05-01``.

    Parameters
    ----------
    value : object
        A CSL date object, or a string a caller stored in its place.

    Returns
    -------
    str
        The date, or the empty string when the value carries no usable parts.
    """
    if isinstance(value, str):
        return value.strip()
    if not isinstance(value, dict):
        return ""
    parts = value.get("date-parts") or []
    if not parts or not isinstance(parts[0], list) or not parts[0]:
        return ""
    pieces = [str(parts[0][0])]
    pieces.extend(f"{part:02d}" if isinstance(part, int) else str(part) for part in parts[0][1:])
    return "-".join(pieces)


def _people_text(names: list[dict[str, str]]) -> str:
    parts = []
    for name in names:
        if "family" in name:
            parts.append(f"{name['family']}, {name.get('given', '')}".strip().rstrip(","))
        else:
            parts.append("{" + str(name.get("literal", "")) + "}")
    return " and ".join(part for part in parts if part)
