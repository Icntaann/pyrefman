"""The BibTeX importer and exporter, built on ``bibtexparser``."""

from __future__ import annotations

from pathlib import Path

from bibtexparser.entrypoint import parse_file, write_string
from bibtexparser.library import Library
from bibtexparser.model import Entry, Field

from ..core.bibtex import BIBTEX_TO_CSL, FIELD_MAP, to_csl
from ..core.importing import ImportedEntry
from ..core.model import Reference

CSL_TO_BIBTEX = {csl: bibtex for bibtex, csl in BIBTEX_TO_CSL.items()}
BIBTEX_FIELDS = {csl: bibtex for bibtex, csl in FIELD_MAP.items()}

#: Fields the exporter writes separately, because their CSL shape is not a plain string.
_STRUCTURED = frozenset({"title", "author", "editor", "issued"})


class BibTeXImporter:
    """Reads a ``.bib`` file and hands the core CSL-shaped entries."""

    name = "bibtex"
    extensions: tuple[str, ...] = (".bib",)

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        library = parse_file(str(path))
        warnings = [str(failure) for failure in library.failed_blocks]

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
    """Writes references as BibTeX, keeping each reference's current citation key."""

    name = "bibtex"
    extension = ".bib"

    def write(self, references: list[Reference], path: Path) -> Path:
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

        for name, value in reference.fields.items():
            if name in _STRUCTURED:
                continue
            target = BIBTEX_FIELDS.get(name)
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
            parts.append(str(name.get("literal", "")))
    return " and ".join(part for part in parts if part)
