"""How one tagged-text dialect spells its tags and its records.

The parser in :mod:`pyrefman_tagged.parser` knows the shape that ISI, RefWorks, Refer and
Ovid share: tag lines, a record header, and continuation lines. A dialect is the table that
tells it which tag means what. Adding a format is adding a value of :class:`Dialect`, not
another parser.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field


@dataclass(frozen=True, kw_only=True)
class Dialect:
    """One tagged-text format's tags, record boundaries and field meanings.

    Attributes
    ----------
    name : str
        Provenance source recorded on every entry, such as ``"isi"``.
    tag_line : re.Pattern of str
        Matches one tag line. Group 1 is the tag, group 2 the value, or ``None`` for a
        tag with no value.
    fields : mapping of str to str
        Tag onto the CSL field it fills. A field is joined from its continuation lines.
    title_tag : str
        The tag whose absence means the record cannot become a reference.
    record_start : str or None
        Tag that opens a record, such as ``"PT"``. ``None`` means a blank line opens it.
    record_end : str or None
        Tag that closes a record, such as ``"ER"``. ``None`` means a blank line closes it.
    blank_line_ends : bool
        Whether a blank line closes the current record.
    type_tags : tuple of str
        Tags that name the item type, tried in order.
    type_names : mapping of str to str
        Lower-cased type value onto its CSL item type.
    default_type : str
        CSL type used when no type value is recognised.
    report_unknown_types : bool
        Whether an unrecognised type value is named in the warnings, not only replaced by
        ``default_type``.
    author_tags : tuple of str
        Tags whose values are author names, one name per line or semicolon.
    editor_tags : tuple of str
        Tags whose values are editor names. They fill CSL ``editor`` instead of
        ``author``, so a dialect with a separate secondary-author tag does not turn an
        editor into a primary author.
    keyword_tags : tuple of str
        Tags whose values are keywords.
    date_tags : tuple of str
        Tags that carry a date, tried in order.
    start_page_tags, end_page_tags, range_page_tags : tuple of str
        Tags for the first page, the last page and a page range already written as one.
    doi_tags : tuple of str
        Tags that carry a DOI.
    doi_search_tags : tuple of str
        Tags whose value may contain a DOI inside a larger string, searched only when no
        ``doi_tags`` value is present.
    identifiers : mapping of str to str
        Tag onto the identifier scheme stored under ``custom.refman.identifiers``.
    structural_tags : frozenset of str
        Tags that are expected bookkeeping and must not be reported as unmapped.
    """

    name: str
    tag_line: re.Pattern[str]
    fields: Mapping[str, str]
    title_tag: str = "TI"
    record_start: str | None = None
    record_end: str | None = None
    blank_line_ends: bool = False
    type_tags: tuple[str, ...] = ()
    type_names: Mapping[str, str] = field(default_factory=dict)
    default_type: str = "article"
    report_unknown_types: bool = False
    author_tags: tuple[str, ...] = ("AU",)
    editor_tags: tuple[str, ...] = ()
    keyword_tags: tuple[str, ...] = ()
    date_tags: tuple[str, ...] = ("PY",)
    start_page_tags: tuple[str, ...] = ()
    end_page_tags: tuple[str, ...] = ()
    range_page_tags: tuple[str, ...] = ()
    doi_tags: tuple[str, ...] = ()
    doi_search_tags: tuple[str, ...] = ()
    identifiers: Mapping[str, str] = field(default_factory=dict)
    structural_tags: frozenset[str] = frozenset()


#: An ISI tag line: two upper-case characters, one space, then the value. A tag may stand
#: alone (``ER``), and a continuation line starts with whitespace instead of a tag.
_ISI_TAG_LINE = re.compile(r"^([A-Z][A-Z0-9])(?:[ \t](.*))?$")

#: ISI's publication, document and type values onto CSL item types. The three tags overlap,
#: so the parser tries them in the dialect's ``type_tags`` order and takes the first it knows.
_ISI_TYPES = {
    "j": "article-journal",
    "b": "book",
    "s": "book",
    "p": "patent",
    "jour": "article-journal",
    "conf": "paper-conference",
    "conv": "paper-conference",
    "proceedings paper": "paper-conference",
    "conference paper": "paper-conference",
    "article": "article-journal",
    "journal paper": "article-journal",
    "review": "article-journal",
    "book": "book",
    "book chapter": "chapter",
    "thesis": "thesis",
    "patent": "patent",
    "editorial material": "article-journal",
    "letter": "article-journal",
    "meeting abstract": "article-journal",
    "correction": "article-journal",
    "erratum": "article-journal",
    "news item": "article-journal",
}

#: A Refer tag line: ``%`` and one code (letters, digits, ``*``, ``$`` or ``@``), then the
#: value after one space. A bare ``%0`` is accepted; the value may be empty.
_REFER_TAG_LINE = re.compile(r"^%([A-Z0-9*$@])(?:[ \t](.*))?$")

#: Refer / BibIX ``%0`` values onto CSL item types. The names are Zotero's ``typeMap`` and
#: ``inputTypeMap`` values, lower-cased; anything else falls back to ``article``.
_REFER_TYPES = {
    "ancient text": "book",
    "artwork": "graphic",
    "audio": "song",
    "audiovisual material": "motion_picture",
    "bill": "legislation",
    "book": "book",
    "book section": "chapter",
    "case": "legal_case",
    "chart or table": "graphic",
    "classical work": "book",
    "computer program": "software",
    "conference paper": "paper-conference",
    "conference proceedings": "paper-conference",
    "dictionary": "entry-dictionary",
    "dictionary entry": "entry-dictionary",
    "edited book": "book",
    "electronic article": "article-journal",
    "electronic book": "book",
    "electronic source": "webpage",
    "encyclopedia": "entry-encyclopedia",
    "encyclopedia article": "entry-encyclopedia",
    "equation": "graphic",
    "figure": "graphic",
    "film or broadcast": "motion_picture",
    "generic": "article",
    "government document": "document",
    "grant": "document",
    "hearing": "hearing",
    "interview": "personal_communication",
    "journal article": "article-journal",
    "legal rule or regulation": "legislation",
    "letter": "personal_communication",
    "magazine article": "article-magazine",
    "manuscript": "manuscript",
    "map": "map",
    "newspaper article": "article-newspaper",
    "online database": "webpage",
    "online multimedia": "webpage",
    "patent": "patent",
    "personal communication": "personal_communication",
    "presentation": "report",
    "report": "report",
    "statute": "legislation",
    "thesis": "thesis",
    "unpublished work": "manuscript",
    "web page": "webpage",
}


#: ISI / Web of Science and its INSPEC and MEDLINE-branded exports.
ISI = Dialect(
    name="isi",
    tag_line=_ISI_TAG_LINE,
    fields={
        "TI": "title",
        "SO": "container-title",
        "JA": "container-title",
        "JI": "container-title-short",
        "J9": "container-title-short",
        "VL": "volume",
        "IS": "issue",
        "PU": "publisher",
        "PI": "publisher-place",
        "SN": "ISSN",
        "LA": "language",
        "AB": "abstract",
    },
    title_tag="TI",
    record_start="PT",
    record_end="ER",
    blank_line_ends=False,
    type_tags=("PT", "TY", "DT"),
    type_names=_ISI_TYPES,
    default_type="article-journal",
    author_tags=("AU",),
    keyword_tags=("KW", "DE", "ID"),
    date_tags=("PY", "PD"),
    start_page_tags=("BP", "BR", "SP"),
    end_page_tags=("EP",),
    range_page_tags=("PS", "AR"),
    doi_tags=("DI", "DO"),
    doi_search_tags=("ID",),
    identifiers={"UT": "wos"},
    structural_tags=frozenset(
        {
            "FN",
            "VR",
            "EF",
            "ER",
            "PT",
            "TY",
            "DT",
            "AU",
            "TI",
            "SO",
            "JA",
            "JI",
            "J9",
            "VL",
            "IS",
            "BP",
            "EP",
            "PS",
            "BR",
            "SP",
            "AR",
            "PY",
            "PD",
            "DI",
            "DO",
            "UT",
            "AB",
            "KW",
            "DE",
            "ID",
            "LA",
            "SN",
            "PU",
            "PI",
            "C1",
            "RP",
            "EM",
            "CR",
            "NR",
            "TC",
            "PG",
            "SC",
            "GA",
            "PV",
            "CO",
        }
    ),
)


#: Refer / BibIX, the percent-tagged format older bibliographic tools wrote. ``%0`` names
#: the type, a blank line separates records, and the remaining tags are fields.
REFER = Dialect(
    name="refer",
    tag_line=_REFER_TAG_LINE,
    fields={
        "T": "title",
        "J": "container-title",
        "B": "container-title",
        "V": "volume",
        "N": "issue",
        "U": "URL",
        "X": "abstract",
    },
    title_tag="T",
    record_start=None,
    record_end=None,
    blank_line_ends=True,
    type_tags=("0",),
    type_names=_REFER_TYPES,
    default_type="article",
    report_unknown_types=True,
    author_tags=("A",),
    keyword_tags=("K",),
    date_tags=("D",),
    range_page_tags=("P",),
    doi_tags=("R",),
)
