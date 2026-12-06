"""The BibTeX importer and exporter, built on ``bibtexparser``."""

from __future__ import annotations

from pathlib import Path

from bibtexparser.entrypoint import parse_string, write_string
from bibtexparser.library import Library
from bibtexparser.model import Entry, Field

from pyrefman.core.importing import ImportedEntry
from pyrefman.core.model import Reference

from .mapping import CSL_TO_BIBTEX, to_csl

#: CSL fields the exporter writes itself, because their shape is not a plain string.
_STRUCTURED = frozenset({"title", "author", "editor", "issued", "container-title"})

#: CSL field back to the BibTeX field. Written out for the same reason as the types.
CSL_TO_BIBTEX_FIELD = {
    "publisher": "publisher",
    "publisher-place": "address",
    "edition": "edition",
    "collection-title": "series",
    "DOI": "doi",
    "ISBN": "isbn",
    "ISSN": "issn",
    "volume": "volume",
    "issue": "number",
    "page": "pages",
    "URL": "url",
    "abstract": "abstract",
    "keyword": "keywords",
    "language": "language",
    "note": "note",
}


def _read_text(path: Path) -> str:
    """Read a .bib file whose encoding depends on the tool that wrote it.

    BibTeX predates UTF-8: libraries exported by older tools are Latin-1, and some editors
    write UTF-16. Refusing those would lose precisely the long-lived collections a
    reference manager is for.
    """
    raw = path.read_bytes()
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


class BibTeXImporter:
    """Reads a ``.bib`` file and hands the core CSL-shaped entries.

    The file's encoding is whatever the tool that wrote it used; see
    :func:`_read_text`. A block that does not parse is reported by its line number and
    skipped, so one broken entry does not cost the rest of the file.

    Attributes
    ----------
    name : str
        ``"bibtex"``, recorded as the provenance source of every field it produces.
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
        return entries_from_text(_read_text(path))


def entries_from_text(text: str) -> tuple[list[ImportedEntry], list[str]]:
    """Parse BibTeX that is already text — from a file, or from a response body.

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
    """Writes references as BibTeX, keeping each reference's current citation key.

    A type BibTeX has no name for is written as ``@misc`` rather than dropped: the
    entry is still worth exporting, and the reader will see the fields.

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
            # A journal article names its container differently from a chapter.
            name = "journal" if reference.type == "article-journal" else "booktitle"
            fields.append(Field(name, container))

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

        if reference.year:
            fields.append(Field("year", reference.year))
        return fields


def _people_text(names: list[dict[str, str]]) -> str:
    parts = []
    for name in names:
        if "family" in name:
            parts.append(f"{name['family']}, {name.get('given', '')}".strip().rstrip(","))
        else:
            parts.append("{" + str(name.get("literal", "")) + "}")
    return " and ".join(part for part in parts if part)
