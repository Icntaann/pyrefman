"""Citation File Format (CFF) files in and out, one entry per file.

CFF is how software and datasets ask to be cited: a YAML document with a
``cff-version``, a ``message``, a ``title`` and the authors, and often a
``preferred-citation`` block naming the paper the software wants cited instead. Because
the format describes one work, a CFF file holds exactly one entry: importing yields one
record and exporting writes one file per record.

The importer reads the document through
:func:`pyrefman.core.encoding.read_text`, so a file saved as UTF-16 or Windows-1252
imports like a UTF-8 one, and it reports what it could not map instead of raising. The
exporter writes UTF-8 YAML, because that is what GitHub, Zenodo and ``cffinit`` read.
"""

from __future__ import annotations

import datetime
import re
from pathlib import Path
from typing import Any

import yaml

from pyrefman.core.encoding import read_text
from pyrefman.core.importing import ImportedEntry
from pyrefman.core.model import Reference

from ._licenses import SPDX_LICENSES

__all__ = ["CffExporter", "CffImporter", "entries_from_text"]

#: The CFF version the exporter writes when the record does not remember one.
DEFAULT_VERSION = "1.2.0"

#: The message a CFF file without one gets, the sentence ``cffinit`` writes.
DEFAULT_MESSAGE = "If you use this software, please cite it using the metadata from this file."

#: CFF's entry types onto the CSL type each one means. CFF's ``type`` defaults to
#: ``software``; a type outside this table is named in the report and read as ``misc``.
_TYPES = {
    "article": "article",
    "book": "book",
    "booklet": "pamphlet",
    "conference": "collection",
    "conference-paper": "paper-conference",
    "dataset": "dataset",
    "manual": "book",
    "misc": "misc",
    "pamphlet": "pamphlet",
    "preprint": "article",
    "proceedings": "collection",
    "report": "report",
    "software": "software",
    "thesis": "thesis",
    "unpublished": "manuscript",
}

#: The CSL types the exporter can name, onto the CFF type each one means. Every other
#: type is written as ``misc``: CFF has no chapter or webpage of its own.
_CSL_TYPES = {
    "article": "article",
    "article-journal": "article",
    "article-magazine": "article",
    "article-newspaper": "article",
    "book": "book",
    "collection": "conference",
    "dataset": "dataset",
    "manuscript": "unpublished",
    "misc": "misc",
    "pamphlet": "pamphlet",
    "paper-conference": "conference-paper",
    "report": "report",
    "software": "software",
    "thesis": "thesis",
}

#: Plain CFF keys and the CSL field each one fills. ``year`` and ``date-released`` are
#: handled together, ``message`` becomes the note and ``abstract`` keeps its line breaks,
#: so none of the three is in this table.
_FIELDS = {
    "license": "license",
    "title": "title",
    "url": "URL",
    "version": "version",
}

#: The CFF key for the repository, in the spellings 1.1.0 and 1.2.0 use.
_REPOSITORY_KEYS = ("repository-code", "repository")

#: The keys an author object may carry that map onto a CSL name.
_AUTHOR_KEYS = frozenset(
    {"affiliation", "family-names", "given-names", "name", "name-particle", "name-suffix", "orcid"}
)

#: The keys the importer understands at the level of the entry it reads.
_KNOWN = frozenset(
    {
        *_FIELDS,
        *_REPOSITORY_KEYS,
        "abstract",
        "authors",
        "cff-version",
        "date-released",
        "doi",
        "identifiers",
        "keywords",
        "message",
        "preferred-citation",
        "type",
        "year",
    }
)

_DATE_SEPARATORS = re.compile(r"[-/.]")


class CffImporter:
    """Reads a CFF document as exactly one entry.

    Parameters
    ----------
    None

    Attributes
    ----------
    name : str
        ``"cff"``, recorded as the provenance source of every field it produces.
    extensions : tuple of str
        ``(".cff",)``. The suffix is unique among the formats pyrefman reads, so a CFF
        file needs no signature.
    """

    name = "cff"
    extensions: tuple[str, ...] = (".cff",)

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        """Read one CFF file.

        Parameters
        ----------
        path : pathlib.Path
            The file to read. It is decoded by
            :func:`pyrefman.core.encoding.read_text`, so UTF-16, Windows-1252 and a
            byte-order mark are read the way every other importer reads them.

        Returns
        -------
        entries : list of ImportedEntry
            Exactly one entry when the document names a work, none when it does not. A
            document with a ``preferred-citation`` block is read as that block.
        warnings : list of str
            What was chosen, guessed or left out, with the file name. A document
            without a title is a report line, because a record with no title cannot be
            cited or filed.

        Notes
        -----
        Nothing raises for the content. Unknown keys are named once per entry and not
        taken, so a file from a newer CFF version still imports what this one maps.
        """
        try:
            text = read_text(path)
        except OSError as error:
            return [], [f"{path.name}: unreadable file ({error})"]

        entries, warnings = entries_from_text(text)
        return entries, [f"{path.name}: {warning}" for warning in warnings]


def entries_from_text(text: str) -> tuple[list[ImportedEntry], list[str]]:
    """Parse CFF that is already text — from a file, or from a response body.

    Parameters
    ----------
    text : str
        The whole document, already decoded.

    Returns
    -------
    entries : list of ImportedEntry
        Exactly one entry when the document names a work, none when it does not. A
        document with a ``preferred-citation`` block is read as that block.
    warnings : list of str
        What was chosen, guessed or left out, without a file name: the caller knows
        which file it read. A document without a title is a report line, because a
        record with no title cannot be cited or filed.

    Notes
    -----
    Nothing raises for the content. Unknown keys are named once per entry and not
    taken, so a file from a newer CFF version still imports what this one maps.
    """
    try:
        document = yaml.safe_load(text)
    except yaml.YAMLError as error:
        return [], [f"not YAML ({error})"]

    if not isinstance(document, dict):
        return [], [f"not a CFF document ({_shape_of(document)})"]

    entry_document, notes = _entry_document(document)
    entry, entry_notes = _read_entry(
        entry_document, document_version=_text(document.get("cff-version"))
    )
    return ([entry] if entry is not None else []), [*notes, *entry_notes]


def _entry_document(document: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """The mapping that describes the work: the preferred citation, else the document.

    CFF lets a software entry name the paper it wants cited through
    ``preferred-citation``. That block is the work a reader wants, so it becomes the
    entry and the choice is reported; the top-level software metadata is then left
    behind, which the report says by naming the block. An empty block carries no title or
    authors and is therefore treated like a missing one: the top-level entry is used.
    """
    preferred = document.get("preferred-citation")
    if isinstance(preferred, dict):
        if preferred:
            return preferred, ["preferred-citation used"]
        return document, ["preferred-citation is empty; the top-level entry was used"]
    if preferred is not None:
        return document, ["preferred-citation is not a mapping; the top-level entry was used"]
    return document, []


def _read_entry(
    item: dict[str, Any], document_version: str | None = None
) -> tuple[ImportedEntry | None, list[str]]:
    """One CFF entry as an imported record, with what could not be carried."""
    notes: list[str] = []
    title = _text(item.get("title"))
    if not title:
        return None, ["no title, no entry — CFF cannot describe a work without one"]

    entry_type = _type_of(item.get("type"), notes)
    fields: dict[str, Any] = {"title": title}
    for name, csl_name in _FIELDS.items():
        value = _text(item.get(name))
        if value:
            fields[csl_name] = value

    message = _text(item.get("message"))
    if message:
        fields["note"] = message

    abstract = _block_text(item.get("abstract"))
    if abstract:
        fields["abstract"] = abstract

    for name in _REPOSITORY_KEYS:
        repository = _text(item.get(name))
        if repository:
            fields["repository"] = repository
            break

    doi = _doi_of(item, notes)
    if doi:
        fields["DOI"] = doi

    names = _names_of(item.get("authors"), notes)
    if names:
        fields["author"] = names

    keywords = _keywords_of(item.get("keywords"), notes)
    if keywords:
        fields["keyword"] = keywords

    issued = _issued_of(item, notes)
    if issued is not None:
        fields["issued"] = issued

    unknown = sorted(set(item) - _KNOWN)
    if unknown:
        notes.append(f"unknown key(s) not imported: {', '.join(unknown)}")

    version = _text(item.get("cff-version")) or document_version
    custom = {"cff-version": version} if version else {}
    entry = ImportedEntry(key="", type=entry_type, fields=fields, source="cff", custom=custom)
    return entry, notes


def _type_of(value: Any, notes: list[str]) -> str:
    """The CSL type for a CFF ``type``, defaulting to ``software`` as CFF does."""
    name = _text(value)
    if name is None:
        return "software"
    csl_type = _TYPES.get(name.lower())
    if csl_type is None:
        notes.append(f"unknown type {name!r}, imported as misc")
        return "misc"
    return csl_type


def _doi_of(item: dict[str, Any], notes: list[str]) -> str | None:
    """The DOI from the top-level key or from an ``identifiers`` entry."""
    doi = _text(item.get("doi"))
    if doi:
        return doi
    identifiers = item.get("identifiers")
    if identifiers is None:
        return None
    if not isinstance(identifiers, list):
        notes.append("identifiers is not a list, left out")
        return None
    other: list[str] = []
    found: str | None = None
    for identifier in identifiers:
        if not isinstance(identifier, dict):
            continue
        kind = _text(identifier.get("type"))
        value = _text(identifier.get("value"))
        if kind is None or value is None:
            continue
        if kind.lower() == "doi" and found is None:
            found = value
        elif kind.lower() != "doi":
            other.append(kind)
    if other:
        notes.append(f"identifier type(s) not imported: {', '.join(sorted(set(other)))}")
    return found


def _names_of(value: Any, notes: list[str]) -> list[dict[str, str]]:
    """CFF author objects as CSL name objects.

    ``name-particle`` and ``name-suffix`` keep their own CSL slots (``non-dropping-particle``
    and ``suffix``) rather than being pasted into the family name, and the per-author
    ``orcid`` and ``affiliation`` stay with the name. An organization is CFF's ``name``,
    which becomes a CSL literal.
    """
    items = value if isinstance(value, list) else [value]
    names: list[dict[str, str]] = []
    unknown: list[str] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        unknown.extend(sorted(set(item) - _AUTHOR_KEYS))
        name: dict[str, str] = {}
        literal = _text(item.get("name"))
        for cff_name, csl_name in (
            ("family-names", "family"),
            ("given-names", "given"),
            ("name-particle", "non-dropping-particle"),
            ("name-suffix", "suffix"),
            ("orcid", "ORCID"),
            ("affiliation", "affiliation"),
        ):
            text = _text(item.get(cff_name))
            if text:
                name[csl_name] = text
        if literal:
            name["literal"] = literal
        if name.get("family") or name.get("literal"):
            names.append(name)
        elif name:
            notes.append("author without a family name or literal left out")
    if unknown:
        notes.append(f"unknown author key(s) not imported: {', '.join(sorted(set(unknown)))}")
    return names


def _keywords_of(value: Any, notes: list[str]) -> str:
    """CFF's keyword list as the comma-separated ``keyword`` field CSL uses."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if not isinstance(value, list):
        notes.append("keywords is not a list, left out")
        return ""
    words = [_text(item) for item in value]
    return ", ".join(word for word in words if word)


def _issued_of(item: dict[str, Any], notes: list[str]) -> dict[str, Any] | None:
    """``date-released`` (more precise) or ``year`` as CSL ``date-parts``."""
    for name in ("date-released", "year"):
        value = item.get(name)
        if value is None:
            continue
        parts = _date_parts(value)
        if parts is not None:
            return {"date-parts": [parts]}
        notes.append(f"{name} is not a date, left out")
    return None


def _date_parts(value: Any) -> list[int] | None:
    """A year, a YAML date or an ISO-ish string as the parts CSL keeps."""
    if isinstance(value, datetime.datetime):
        return [value.year, value.month, value.day]
    if isinstance(value, datetime.date):
        return [value.year, value.month, value.day]
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return [value] if value else None
    if isinstance(value, str):
        parts = [int(piece) for piece in _DATE_SEPARATORS.split(value.strip()) if piece.isdigit()]
        return parts[:3] or None
    return None


def _text(value: Any) -> str | None:
    """A CFF scalar as stripped text, empty when the value is not one."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, datetime.date):
        return value.isoformat()
    if isinstance(value, str | int | float):
        return str(value).strip() or None
    return None


def _block_text(value: Any) -> str | None:
    """A CFF text block exactly as YAML read it, its line breaks included.

    A literal ``|`` block ends in a newline and keeps every break inside it, which is the
    paragraph structure of the abstract. Stripping it the way a one-line scalar is
    stripped would silently reflow the text.
    """
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, str | int | float):
        return str(value) or None
    return None


def _shape_of(document: Any) -> str:
    """A short phrase for what the document held instead of a mapping."""
    if document is None:
        return "an empty document"
    if isinstance(document, list):
        return "a YAML sequence, not a mapping"
    return f"a YAML {type(document).__name__}, not a mapping"


class CffExporter:
    """Writes references as CFF documents, one file per record.

    Parameters
    ----------
    None

    Attributes
    ----------
    name : str
        ``"cff"``, the format name ``export_to`` asks for.
    extensions : tuple of str
        ``(".cff",)``.
    """

    name = "cff"
    extensions: tuple[str, ...] = (".cff",)

    def write(self, references: list[Reference], path: Path) -> Path:
        """Write one CFF document per reference.

        Parameters
        ----------
        references : list of Reference
            The records to write, in the order given. The first goes to ``path``; every
            further record gets a sibling named ``<stem>-<key>.cff``, because one CFF
            file describes one work. A record without a key falls back to its running
            number.
        path : pathlib.Path
            The file to write for the first record. Overwritten if it exists.

        Returns
        -------
        pathlib.Path
            The requested path, which exists after the call: it holds the first record,
            or nothing when there was no record to write.

        Notes
        -----
        The document is UTF-8 YAML with one top-level mapping. A ``cff-version`` the
        record remembers is written again; otherwise the exporter names
        :data:`DEFAULT_VERSION`. A record without a note gets :data:`DEFAULT_MESSAGE`,
        the sentence ``cffinit`` writes, because CFF requires a message. A title is
        written only when the record has one — inventing one would make the file import
        as a different record.
        """
        if not references:
            path.write_text("", encoding="utf-8")
            return path
        _write_document(references[0], path)
        for position, reference in enumerate(references[1:], start=2):
            _write_document(reference, _sibling_of(path, reference, position))
        return path


def _sibling_of(path: Path, reference: Reference, position: int) -> Path:
    """The file a further record is written to: ``<stem>-<key>.cff`` beside ``path``."""
    key = reference.citation_key.strip()
    if not key or "/" in key or "\\" in key or key in {".", ".."}:
        key = str(position)
    return path.with_name(f"{path.stem}-{key}.cff")


def _write_document(reference: Reference, path: Path) -> None:
    """Write one reference as one UTF-8 CFF document."""
    text = yaml.dump(
        _document_of(reference),
        Dumper=_Dumper,
        allow_unicode=True,
        default_flow_style=False,
        sort_keys=False,
        width=4096,
    )
    path.write_text(text, encoding="utf-8")


#: The only ``type`` values CFF 1.2 accepts at the top level of a document.
_ROOT_TYPES = frozenset({"dataset", "software"})


def _document_of(reference: Reference) -> dict[str, Any]:
    """One reference as the top-level mapping a CFF file holds.

    CFF 1.2 allows only ``software`` and ``dataset`` at the root. A record of another
    type therefore travels as the ``preferred-citation`` of a software envelope, which
    is the one shape the schema has for a book, report or article. A record without the
    title and authors that block requires cannot be wrapped; its fields stay at the root
    so the file still carries what the record says, even though it is then incomplete.
    """
    cff_type = _CSL_TYPES.get(reference.type, "misc")
    document: dict[str, Any] = {
        "cff-version": _version_of(reference),
        "message": _field_text(reference, "note") or DEFAULT_MESSAGE,
    }
    title = _field_text(reference, "title")
    if title:
        document["title"] = title
    document["type"] = cff_type if cff_type in _ROOT_TYPES else "software"

    authors = _export_names(reference.fields.get("author"))
    if authors:
        document["authors"] = authors

    if cff_type in _ROOT_TYPES:
        _add_entry_fields(document, reference)
    elif title and authors:
        citation: dict[str, Any] = {"type": cff_type, "title": title, "authors": authors}
        _add_entry_fields(citation, reference)
        document["preferred-citation"] = citation
    else:
        _add_entry_fields(document, reference)
    return document


def _add_entry_fields(document: dict[str, Any], reference: Reference) -> None:
    """Add the fields a root document and a preferred citation both may carry."""
    released = _released_of(reference)
    if released:
        document["date-released"] = released

    doi = _field_text(reference, "DOI")
    if doi:
        document["identifiers"] = [{"type": "doi", "value": doi}]
    for name, cff_name in (("URL", "url"), ("repository", "repository-code")):
        value = _field_text(reference, name)
        if value:
            document[cff_name] = value

    abstract = reference.fields.get("abstract")
    if isinstance(abstract, str) and abstract.strip():
        document["abstract"] = abstract
    keywords = _export_keywords(reference)
    if keywords:
        document["keywords"] = keywords

    license_identifier = _field_text(reference, "license")
    if license_identifier in SPDX_LICENSES:
        document["license"] = license_identifier
    version = _field_text(reference, "version")
    if version:
        document["version"] = version


def _version_of(reference: Reference) -> str:
    """The ``cff-version`` the record remembers, or the default for a new file."""
    remembered = reference.refman_extra.get("cff-version")
    if isinstance(remembered, str) and remembered.strip():
        return remembered.strip()
    return DEFAULT_VERSION


def _export_names(value: Any) -> list[dict[str, str]]:
    """CSL name objects as the CFF author objects the importer reads back."""
    if not isinstance(value, list):
        return []
    authors: list[dict[str, str]] = []
    for name in value:
        if not isinstance(name, dict):
            continue
        literal = _field_text_of(name, "literal")
        family = _field_text_of(name, "family")
        if literal and not family:
            authors.append({"name": literal})
            continue
        author: dict[str, str] = {}
        for csl_name, cff_name in (
            ("family", "family-names"),
            ("given", "given-names"),
            ("non-dropping-particle", "name-particle"),
            ("suffix", "name-suffix"),
            ("ORCID", "orcid"),
            ("affiliation", "affiliation"),
        ):
            text = _field_text_of(name, csl_name)
            if text:
                author[cff_name] = text
        dropping = _field_text_of(name, "dropping-particle")
        if dropping and "name-particle" not in author:
            author["name-particle"] = dropping
        if author:
            authors.append(author)
    return authors


def _export_keywords(reference: Reference) -> list[str]:
    """The comma-separated ``keyword`` field as CFF's list of words."""
    keyword = _field_text(reference, "keyword")
    return [word.strip() for word in keyword.split(",") if word.strip()]


def _released_of(reference: Reference) -> str:
    """``issued`` as an ISO date when the record has a full one, empty otherwise.

    CFF 1.2 requires ``YYYY-MM-DD``. A year or a month alone would need a month and a day
    invented, which a citation would then show as the real release date, so a partial date
    is left out instead.
    """
    issued = reference.fields.get("issued")
    if not isinstance(issued, dict):
        return ""
    parts = issued.get("date-parts")
    if not isinstance(parts, list) or not parts or not isinstance(parts[0], list):
        return ""
    values = parts[0][:3]
    if len(values) != 3 or any(
        not isinstance(value, int) or isinstance(value, bool) for value in values
    ):
        return ""
    try:
        return datetime.date(*values).isoformat()
    except ValueError:
        return ""


def _field_text(reference: Reference, name: str) -> str:
    """A scalar field of a reference as stripped text, empty when it carries none."""
    return _field_text_of(reference.fields, name)


def _field_text_of(fields: dict[str, Any], name: str) -> str:
    """A scalar value as stripped text, empty when it is not one."""
    value = fields.get(name)
    if value is None or isinstance(value, bool):
        return ""
    if isinstance(value, str | int | float):
        return str(value).strip()
    return ""


class _Dumper(yaml.SafeDumper):
    """A safe YAML dumper that writes multiline text as a readable literal block."""

    def ignore_aliases(self, data: object) -> bool:
        """Never write an anchor and an alias for one value.

        A record whose type is not ``software`` repeats its authors in the top-level
        entry and in ``preferred-citation``. PyYAML would write the second as ``*id001``,
        which a person editing the file cannot read and a CFF reader does not expect.

        Parameters
        ----------
        data : object
            The value about to be represented. Ignored: every value is written in full.

        Returns
        -------
        bool
            Always ``True``.
        """
        return True


def _represent_text(dumper: yaml.SafeDumper, value: str) -> yaml.ScalarNode:
    """Write a string with line breaks as ``|``, the shape a CFF abstract has."""
    style = "|" if "\n" in value else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", value, style=style)


_Dumper.add_representer(str, _represent_text)
