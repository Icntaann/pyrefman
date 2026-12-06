"""Reading and writing BibTeX and BibLaTeX, mapped onto CSL.

One declaration per concept drives both directions: :data:`TYPE_SPECS` is read as a
``biblatex -> CSL`` table on import and a ``CSL -> biblatex`` table on export, and
:data:`FIELD_SPECS` does the same for fields. A spelling is added once, in the row that
owns it, and both the reader and the writer see it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class TypeSpec:
    """One entry-type spelling and the CSL type it stands for.

    Attributes
    ----------
    biblatex : str
        The type written after ``@``, in lower case.
    csl : str
        The CSL item type the spelling means.
    writes : bool
        Whether the exporter uses this spelling for ``csl``. Import-only spellings —
        ``phdthesis``, ``techreport``, ``incollection`` — leave it false, because the
        exporter picks one name per CSL type.
    """

    biblatex: str
    csl: str
    writes: bool = False


#: Every entry type either dialect may use. The order matters on import: the first row
#: for a spelling wins, so the two ``article`` rows keep ``article-journal`` as what a
#: plain BibTeX ``@article`` means while ``article`` itself exports as ``@article``.
TYPE_SPECS = (
    TypeSpec("article", "article-journal", writes=True),
    TypeSpec("article", "article", writes=True),
    TypeSpec("book", "book", writes=True),
    TypeSpec("booklet", "pamphlet", writes=True),
    TypeSpec("inbook", "chapter", writes=True),
    TypeSpec("incollection", "chapter"),
    TypeSpec("inproceedings", "paper-conference", writes=True),
    TypeSpec("conference", "paper-conference"),
    TypeSpec("manual", "report"),
    TypeSpec("mastersthesis", "thesis"),
    TypeSpec("misc", "article"),
    TypeSpec("online", "webpage", writes=True),
    TypeSpec("patent", "patent", writes=True),
    TypeSpec("periodical", "periodical", writes=True),
    TypeSpec("phdthesis", "thesis"),
    TypeSpec("proceedings", "book"),
    TypeSpec("report", "report", writes=True),
    TypeSpec("software", "software", writes=True),
    TypeSpec("techreport", "report"),
    TypeSpec("thesis", "thesis", writes=True),
    TypeSpec("unpublished", "manuscript", writes=True),
)

#: Import direction. Read in reverse so the first row for a spelling is the one that
#: lands in the dictionary: ``@article`` means ``article-journal``, not ``article``.
BIBTEX_TO_CSL = {spec.biblatex: spec.csl for spec in reversed(TYPE_SPECS)}

#: Export direction, from the rows that mark themselves as the spelling to write.
CSL_TO_BIBTEX = {spec.csl: spec.biblatex for spec in reversed(TYPE_SPECS) if spec.writes}

#: CSL types whose container is a journal. Its field is ``journaltitle``; every other
#: container is a ``booktitle``. BibLaTeX draws the same distinction.
JOURNAL_TYPES = frozenset({"article-journal", "periodical"})


@dataclass(frozen=True)
class FieldSpec:
    """One field, its CSL slot, and the spellings either direction uses.

    Attributes
    ----------
    csl : str
        The CSL field name.
    biblatex : str
        The spelling the exporter writes, and what the importer reads when ``reads``
        is empty.
    reads : tuple of str
        Every spelling the importer accepts, in precedence order. The first one
        present wins, so a file carrying both dialects keeps the BibTeX field.
    """

    csl: str
    biblatex: str
    reads: tuple[str, ...] = ()


#: Where a field lands when its value is already the shape CSL wants. Fields whose value
#: needs reshaping — ``title``/``subtitle``, ``date``, ``urldate``, ``eprint``,
#: ``author`` and ``editor`` — are handled in :func:`to_csl` and by the exporter instead.
FIELD_SPECS = (
    FieldSpec("edition", "edition"),
    FieldSpec("collection-title", "series"),
    FieldSpec("DOI", "doi"),
    FieldSpec("ISBN", "isbn"),
    FieldSpec("ISSN", "issn"),
    FieldSpec("volume", "volume"),
    FieldSpec("issue", "number"),
    FieldSpec("page", "pages"),
    FieldSpec("number-of-pages", "pagetotal"),
    FieldSpec("URL", "url"),
    FieldSpec("abstract", "abstract"),
    FieldSpec("keyword", "keywords"),
    FieldSpec("language", "language"),
    FieldSpec("note", "note"),
    FieldSpec("version", "version"),
    FieldSpec("title-short", "shorttitle"),
    FieldSpec("publisher", "publisher", reads=("publisher", "institution")),
    FieldSpec("publisher-place", "location", reads=("address", "location")),
    FieldSpec("container-title", "booktitle", reads=("journal", "journaltitle", "booktitle")),
)

#: Export direction, derived from the same rows: CSL field name to written spelling.
CSL_TO_BIBTEX_FIELD = {spec.csl: spec.biblatex for spec in FIELD_SPECS}

_PEOPLE = re.compile(r"\s+and\s+", re.IGNORECASE)
_YEAR_MONTH_DAY = re.compile(r"^(\d{4})(?:-(\d{1,2}))?(?:-(\d{1,2}))?")


def csl_type(entry_type: str) -> tuple[str, str | None]:
    """The CSL type for a BibTeX or BibLaTeX entry type, plus a fallback warning.

    Parameters
    ----------
    entry_type : str
        The type as written after the ``@``, in any case.

    Returns
    -------
    type : str
        A CSL item type. ``"article"`` when the type is not in :data:`TYPE_SPECS`,
        because refusing the entry would cost the whole work.
    warning : str or None
        What was guessed, for the import report. ``None`` when the type was known.
    """
    key = entry_type.lower()
    if key in BIBTEX_TO_CSL:
        return BIBTEX_TO_CSL[key], None
    return "article", f"unknown BibTeX type @{entry_type} treated as article"


def people(raw: str) -> list[dict[str, str]]:
    """``Smith, Jane and Doe, John`` as CSL name objects.

    A value wrapped in braces is one corporate name: BibTeX itself would read
    ``{Barnes and Noble}`` as a single author, and splitting it would invent two.

    Parameters
    ----------
    raw : str
        The field value as the file wrote it.

    Returns
    -------
    list of dict
        One CSL name per author. ``Family, Given`` becomes ``family`` and ``given``; a
        name without a comma becomes ``literal``, because guessing which part is the
        family name would sometimes guess wrong.
    """
    value = raw.strip()
    if value.startswith("{") and value.endswith("}"):
        return [{"literal": value[1:-1].strip()}]

    names = []
    for chunk in _PEOPLE.split(value):
        chunk = chunk.strip()
        if not chunk:
            continue
        if "," in chunk:
            family, given = chunk.split(",", 1)
            names.append({"family": family.strip(), "given": given.strip()})
        else:
            names.append({"literal": chunk})
    return names


def to_csl(fields: dict[str, str], entry_type: str) -> tuple[str, dict[str, Any], list[str]]:
    """Convert one entry's fields to ``(csl_type, csl_fields, warnings)``.

    Field names arrive in whatever case the file used; BibTeX treats them as
    case-insensitive, so we do too.

    Parameters
    ----------
    fields : dict
        The entry's fields as the parser read them.
    entry_type : str
        The type after the ``@``, used to pick the CSL type.

    Returns
    -------
    type : str
        The CSL item type.
    fields : dict
        CSL fields. Mapped names are renamed, ``author`` and ``editor`` become name
        objects, ``date`` or ``year`` becomes ``issued``, ``urldate`` becomes
        ``accessed`` and an ``eprint`` adds a URL or a note. Fields with no CSL
        counterpart are dropped rather than renamed to something invented.
    warnings : list of str
        What was guessed, empty when nothing was.
    """
    csl, warning = csl_type(entry_type)
    warnings = [warning] if warning else []
    lowered = {name.lower(): value for name, value in fields.items()}

    converted: dict[str, Any] = {}
    for spec in FIELD_SPECS:
        value = _first(lowered, *(spec.reads or (spec.biblatex,)))
        if value is not None:
            converted[spec.csl] = value

    title = _joined_title(lowered.get("title"), lowered.get("subtitle"))
    if title is not None:
        converted["title"] = title

    for role in ("author", "editor"):
        if role in lowered:
            converted[role] = people(lowered[role])

    issued = _date_parts(lowered.get("date")) or _year_parts(lowered.get("year"))
    if issued is not None:
        converted["issued"] = {"date-parts": [issued]}

    accessed = _date_parts(lowered.get("urldate"))
    if accessed is not None:
        converted["accessed"] = {"date-parts": [accessed]}

    _apply_eprint(lowered, converted)

    return csl, converted, warnings


def _first(fields: dict[str, str], *names: str) -> str | None:
    for name in names:
        value = fields.get(name)
        if value is not None and value != "":
            return value
    return None


def _joined_title(title: str | None, subtitle: str | None) -> str | None:
    """BibLaTeX's two title fields as the one string CSL records."""
    if title and subtitle:
        return f"{title}: {subtitle}"
    return title or subtitle


def _date_parts(raw: str | None) -> list[int] | None:
    """``YYYY``, ``YYYY-MM`` or ``YYYY-MM-DD`` as CSL date parts."""
    if not raw:
        return None
    match = _YEAR_MONTH_DAY.match(raw.strip())
    if match is None:
        return None
    return [int(part) for part in match.groups() if part is not None]


def _year_parts(raw: str | None) -> list[int | str] | None:
    """The BibTeX ``year`` field as CSL date parts, keeping a range or a word as text."""
    if not raw:
        return None
    return [_int_or_raw(raw)]


def _apply_eprint(fields: dict[str, str], converted: dict[str, Any]) -> None:
    """BibLaTeX's ``eprint`` and ``eprinttype`` as a URL and a note.

    An arXiv identifier names a page on arxiv.org; another archive has no address we
    can build, so its name goes into the note instead.
    """
    eprint = fields.get("eprint")
    if not eprint:
        return
    kind = (fields.get("eprinttype") or "").strip()
    identifier = eprint.strip()
    if kind.lower() == "arxiv":
        converted.setdefault("URL", f"https://arxiv.org/abs/{identifier}")
        label = "arXiv"
    else:
        label = kind or "eprint"
    note = f"{label} eprint: {identifier}"
    existing = converted.get("note")
    converted["note"] = f"{existing}; {note}" if existing else note


def _int_or_raw(year: str) -> int | str:
    try:
        return int(year.strip())
    except ValueError:
        return year.strip()
