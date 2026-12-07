"""Reading MEDLINE exports from PubMed: the tagged ``.nbib`` file and PubMed XML.

Both variants describe the same work, so one importer reads them and decides from the
file's content which parser applies. The citation fields survive — PMID, DOI, title,
authors, journal and its abbreviation, volume, issue, pages, publication date and
abstract. MeSH headings and the other clinical metadata are not mapped; unmapped tags and
elements are named once per file rather than once per record.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from pyrefman.core.encoding import read_text
from pyrefman.core.importing import ImportedEntry
from pyrefman.core.selection import Signature

__all__ = ["MedlineImporter", "entries_from_text"]

#: A MEDLINE tag line: two to four upper-case characters, ``- ``, then the value.
#: Real exports also drop the space after the dash (``PMID-22664220``) or the padding
#: before it (``TI-``), so both are tolerated.
_TAG_LINE = re.compile(r"^([A-Z][A-Z0-9]{1,3})\s*-\s?(.*)$")

#: What an XML document may carry before its first element.
_XML_START = re.compile(r"^(?:\ufeff|\s)*(?:<\?.*?\?>)?\s*(?:<!--.*?-->\s*)*<", re.DOTALL)

#: Runs of whitespace, collapsed when a value is unfolded or read out of XML.
_SPACES = re.compile(r"\s+")

#: The tags whose values fill a CSL field, in reading order.
_FIELDS = {
    "TI": "title",
    "AB": "abstract",
    "JT": "container-title",
    "TA": "container-title-short",
    "VI": "volume",
    "IP": "issue",
    "PG": "page",
}

#: The tags that carry identity, identifiers and the item type rather than a CSL field.
_IDENTITY_TAGS = frozenset({"PMID", "LID", "AID", "PT"})

#: Every tag the importer reads; anything else is named in the report once per file.
#: ``DP`` fills ``issued``; ``SO`` is known but deliberately unmapped, because it repeats
#: the journal, volume, issue and pages that their own tags already carry.
_KNOWN_TAGS = frozenset(_FIELDS) | _IDENTITY_TAGS | frozenset({"FAU", "AU", "DP", "SO"})

#: Every XML element the importer reads or needs as a structural wrapper. Anything else
#: under a ``PubmedArticle`` is named in the report once per file, so a richer document
#: says what it carried instead of losing it silently.
_KNOWN_ELEMENTS = frozenset(
    {
        "PubmedArticle",
        "MedlineCitation",
        "PMID",
        "Article",
        "ArticleTitle",
        "ArticleDate",
        "Journal",
        "JournalIssue",
        "PubDate",
        "MedlineDate",
        "Year",
        "Month",
        "Day",
        "Volume",
        "Issue",
        "Title",
        "ISOAbbreviation",
        "Pagination",
        "MedlinePgn",
        "StartPage",
        "EndPage",
        "ELocationID",
        "Abstract",
        "AbstractText",
        "AuthorList",
        "Author",
        "LastName",
        "ForeName",
        "Initials",
        "Suffix",
        "CollectiveName",
        "PublicationTypeList",
        "PublicationType",
        "MedlineJournalInfo",
        "MedlineTA",
        "PubmedData",
        "ArticleIdList",
        "ArticleId",
    }
)

#: A publication type that names a CSL item type other than a journal article.
_PUBLICATION_TYPES = {"book": "book", "technical report": "report"}

#: Month names and abbreviations onto their number. PubMed writes both and both forms.
_MONTHS = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}


class MedlineImporter:
    """Reads a PubMed export, tagged or XML, and hands the core CSL-shaped entries.

    The file's content decides the parser: an XML document is read as PubMed XML and
    anything else as the tagged MEDLINE format. The extension says nothing, because both
    variants are exported as ``.xml`` and the tagged one is also renamed ``.nbib``.

    Attributes
    ----------
    name : str
        ``"medline"``, recorded as the provenance source of every field it produces.
    extensions : tuple of str
        ``(".nbib", ".xml")``.
    signatures : tuple of Signature
        A line-start regex on the ``PMID-`` tag and the ``PubmedArticleSet`` XML root,
        so the importer is picked by content when another plugin claims ``.xml``.
    priority : int
        ``0``. The XML root is specific enough that no other PubMed dialect competes.
    """

    name = "medline"
    extensions: tuple[str, ...] = (".nbib", ".xml")
    signatures: tuple[Signature, ...] = (
        Signature(kind="regex", value=r"(?m)^PMID\s*-\s?"),
        Signature(kind="xml-root", value="PubmedArticleSet"),
    )
    priority = 0

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        """Read one PubMed export.

        Parameters
        ----------
        path : pathlib.Path
            The file to read. It is decoded by
            :func:`pyrefman.core.encoding.read_text`, so UTF-16, Windows-1252 and a
            byte-order mark are read the way every other importer reads them.

        Returns
        -------
        entries : list of ImportedEntry
            One per record that carries a title, in file order. ``key`` is empty:
            PubMed writes no citation key, and the manager derives one.
        warnings : list of str
            What was skipped or left out, prefixed with the file name. A record without
            a title is named and not imported; unmapped tags and clinical metadata are
            named once for the file rather than once per record.

        Notes
        -----
        Nothing raises for the content. A file that is neither variant yields no entries
        and a reason, and a malformed XML document becomes a report line.
        """
        try:
            text = read_text(path)
        except OSError as error:
            return [], [f"{path.name}: unreadable file ({error})"]
        if not text.strip():
            return [], [f"{path.name}: empty file"]
        entries, warnings = entries_from_text(text)
        return entries, [f"{path.name}: {warning}" for warning in warnings]


def entries_from_text(text: str) -> tuple[list[ImportedEntry], list[str]]:
    """Parse a PubMed export that is already text.

    Parameters
    ----------
    text : str
        The whole document, already decoded. Tagged MEDLINE and PubMed XML are both
        accepted; the content decides which parser runs.

    Returns
    -------
    entries : list of ImportedEntry
        One per record that carries a title, in document order. ``key`` is empty:
        PubMed writes no citation key, and the manager derives one.
    warnings : list of str
        What was skipped or left out, without a file name. :meth:`MedlineImporter.load`
        prefixes each line with the name of the file it read.
    """
    if _XML_START.match(text):
        return _entries_from_xml(text)
    return _entries_from_nbib(text)


def _entries_from_nbib(text: str) -> tuple[list[ImportedEntry], list[str]]:
    """The tagged format: records of ``TAG- value`` lines, wrapped at six columns."""
    records = _records(text)
    if not records:
        return [], ["no MEDLINE records found"]

    entries: list[ImportedEntry] = []
    warnings: list[str] = []
    unmapped: set[str] = set()
    for position, record in enumerate(records, start=1):
        values = _values(record)
        unmapped.update(set(values) - _KNOWN_TAGS)
        entry, notes = _entry_from_values(values, position)
        warnings.extend(notes)
        if entry is not None:
            entries.append(entry)
    if unmapped:
        warnings.append(f"unmapped MEDLINE tag(s) not imported: {', '.join(sorted(unmapped))}")
    return entries, warnings


def _records(text: str) -> list[list[tuple[str, str]]]:
    """Split the file into records, unfolding continuation lines into their tag.

    A blank line ends a record, and so does a ``PMID`` line: a real export separates
    records both ways. A line that is neither a tag nor an indented continuation is
    ignored, which is what a stray sentence between two records costs.
    """
    records: list[list[tuple[str, str]]] = []
    current: list[tuple[str, str]] = []
    after_blank = True
    for raw in text.splitlines():
        if not raw.strip():
            after_blank = True
            continue
        if raw[:1].isspace():
            if current:
                tag, value = current[-1]
                current[-1] = (tag, f"{value} {raw.strip()}".strip())
            after_blank = False
            continue
        match = _TAG_LINE.match(raw)
        if match is None:
            continue
        tag, value = match.group(1).upper(), match.group(2).strip()
        if current and (tag == "PMID" or after_blank):
            records.append(current)
            current = []
        current.append((tag, value))
        after_blank = False
    if current:
        records.append(current)
    return records


def _values(record: list[tuple[str, str]]) -> dict[str, list[str]]:
    """A record's values by tag, in the order the file wrote them."""
    values: dict[str, list[str]] = {}
    for tag, value in record:
        values.setdefault(tag, []).append(value)
    return values


def _entry_from_values(
    values: dict[str, list[str]], position: int
) -> tuple[ImportedEntry | None, list[str]]:
    """One tagged record as an entry, or the reason it cannot become one."""
    pmid = _first(values.get("PMID", []))
    title = _joined(values.get("TI", []), " ")
    if not title:
        where = f"record {position}" + (f" (PMID {pmid})" if pmid else "")
        return None, [f"{where}: no title; skipped"]

    fields: dict[str, Any] = {"title": title}
    authors = _nbib_authors(values)
    if authors:
        fields["author"] = authors
    for tag, name in _FIELDS.items():
        if tag == "TI":
            continue
        value = _joined(values.get(tag, []), "\n" if tag == "AB" else " ")
        if value:
            fields[name] = value

    issued = _date_parts_of(_first(values.get("DP", [])))
    if issued is not None:
        fields["issued"] = {"date-parts": [issued]}
    doi = _nbib_doi(values)
    if doi:
        fields["DOI"] = doi

    return (
        ImportedEntry(
            key="",
            type=_item_type(values.get("PT", [])),
            fields=fields,
            source="medline",
            custom=_pmid_identifiers(pmid),
        ),
        [],
    )


def _first(values: list[str]) -> str:
    """The first non-empty value, or an empty string."""
    return next((value for value in values if value), "")


def _joined(values: list[str], separator: str) -> str:
    """The non-empty values joined in file order, empty when there are none."""
    return separator.join(value for value in values if value)


def _nbib_authors(values: dict[str, list[str]]) -> list[dict[str, str]]:
    """The record's authors: every ``FAU`` when one exists, else every ``AU``."""
    full = [name for name in (_full_name(value) for value in values.get("FAU", [])) if name]
    if full:
        return full
    return [name for name in (_short_name(value) for value in values.get("AU", [])) if name]


def _full_name(value: str) -> dict[str, str] | None:
    """``Family, Given[, Suffix]`` as a CSL name; a mononym stays a family name."""
    parts = [part.strip() for part in value.split(",")]
    if not parts or not parts[0]:
        return None
    name = {"family": parts[0]}
    if len(parts) > 1 and parts[1]:
        name["given"] = parts[1]
    if len(parts) > 2 and parts[2]:
        name["suffix"] = parts[2]
    return name


def _short_name(value: str) -> dict[str, str] | None:
    """``Family Initials`` as a CSL name, the form ``AU`` uses.

    The last token is read as initials only when it looks like them, so a multi-word
    family name is not split in the middle.
    """
    text = _SPACES.sub(" ", value).strip()
    if not text:
        return None
    if "," in text:
        return _full_name(text)
    parts = text.split()
    if len(parts) > 1 and re.fullmatch(r"[A-Z]{1,4}\.?", parts[-1]):
        return {"family": " ".join(parts[:-1]), "given": parts[-1].rstrip(".")}
    return {"family": text}


def _nbib_doi(values: dict[str, list[str]]) -> str:
    """The DOI from ``LID``/``AID``, with its ``[doi]`` or ``doi:`` marker removed."""
    for tag in ("LID", "AID"):
        for value in values.get(tag, []):
            doi = _doi_of(value)
            if doi:
                return doi
    return ""


def _doi_of(value: str) -> str:
    """One identifier value as a bare DOI, or an empty string for any other kind."""
    text = value.strip()
    lowered = text.lower()
    if lowered.endswith("[doi]"):
        text = text[:-5].strip()
    elif lowered.startswith("doi:"):
        text = text[4:].strip()
    elif re.search(r"\[[^\]]+\]\s*$", text):
        return ""
    return text if text.startswith("10.") else ""


def _pmid_identifiers(pmid: str) -> dict[str, Any]:
    """PubMed's id in the custom slot, because CSL has no field for it."""
    return {"identifiers": {"pmid": pmid}} if pmid else {}


def _item_type(publication_types: list[str]) -> str:
    """A CSL item type from the record's publication types."""
    for value in publication_types:
        csl_type = _PUBLICATION_TYPES.get(value.strip().lower())
        if csl_type is not None:
            return csl_type
    return "article-journal"


def _date_parts_of(value: str) -> list[int] | None:
    """A MEDLINE date (``2016``, ``2016 Apr 19``, ``2010 06``) as CSL date parts.

    The year is required; a month or day is taken only when the next token really is
    one. A season or a month range yields the year and, when it opens with a month
    name, that month — never a guessed day.
    """
    tokens = [token for token in re.split(r"[\s,/\-]+", value.strip()) if token]
    year_index = next((index for index, token in enumerate(tokens) if _is_year(token)), None)
    if year_index is None:
        return None
    parts = [int(tokens[year_index])]
    rest = tokens[year_index + 1 :]
    if rest:
        month = _month_of(rest[0])
        if month is not None:
            parts.append(month)
            rest = rest[1:]
    if len(parts) == 2 and rest and rest[0].isdigit() and 1 <= int(rest[0]) <= 31:
        parts.append(int(rest[0]))
    return parts


def _is_year(token: str) -> bool:
    """Whether a token is a four-digit year."""
    return len(token) == 4 and token.isdigit()


def _month_of(token: str) -> int | None:
    """A month number or a month name/abbreviation (``Dec``, ``07``) as its number."""
    text = token.strip().lower()
    if text.isdigit() and 1 <= int(text) <= 12:
        return int(text)
    return _MONTHS.get(text[:3])


# --- XML -------------------------------------------------------------------


def _entries_from_xml(text: str) -> tuple[list[ImportedEntry], list[str]]:
    """The PubMed XML variant: one entry per ``PubmedArticle``."""
    try:
        root = ET.fromstring(text)
    except ET.ParseError as error:
        return [], [f"cannot parse PubMed XML ({error})"]

    records = [element for element in root.iter() if _local(element.tag) == "PubmedArticle"]
    if not records:
        return [], ["no PubmedArticle records found"]

    entries: list[ImportedEntry] = []
    warnings: list[str] = []
    for position, record in enumerate(records, start=1):
        entry, notes = _xml_entry(record, position)
        warnings.extend(notes)
        if entry is not None:
            entries.append(entry)

    unmapped = {
        _local(element.tag) for record in records for element in record.iter()
    } - _KNOWN_ELEMENTS
    if unmapped:
        warnings.append(
            f"unmapped PubMed XML element(s) not imported: {', '.join(sorted(unmapped))}"
        )
    return entries, warnings


def _xml_entry(record: ET.Element, position: int) -> tuple[ImportedEntry | None, list[str]]:
    """One ``PubmedArticle`` as an entry, or the reason it cannot become one."""
    citation = _child(record, "MedlineCitation")
    article = _child(citation, "Article")
    pmid = _text(_child(citation, "PMID")) or _xml_pmid(record)
    title = _text(_child(article, "ArticleTitle"))
    if not title:
        where = f"record {position}" + (f" (PMID {pmid})" if pmid else "")
        return None, [f"{where}: no title; skipped"]

    fields: dict[str, Any] = {"title": title}
    authors = _xml_authors(article)
    if authors:
        fields["author"] = authors

    journal = _child(article, "Journal")
    container = _text(_child(journal, "Title"))
    if container:
        fields["container-title"] = container
    short = _text(_child(_child(citation, "MedlineJournalInfo"), "MedlineTA"))
    if not short:
        short = _text(_child(journal, "ISOAbbreviation"))
    if short:
        fields["container-title-short"] = short

    issue = _child(journal, "JournalIssue")
    for element, name in (("Volume", "volume"), ("Issue", "issue")):
        value = _text(_child(issue, element))
        if value:
            fields[name] = value
    page = _xml_pages(article)
    if page:
        fields["page"] = page

    issued = _xml_issued(issue)
    if issued is None:
        issued = _xml_article_date(article)
    if issued is not None:
        fields["issued"] = {"date-parts": [issued]}
    abstract = _xml_abstract(article)
    if abstract:
        fields["abstract"] = abstract
    doi = _xml_doi(record, article)
    if doi:
        fields["DOI"] = doi

    publication_types = [_text(element) for element in _descendants(article, "PublicationType")]
    return (
        ImportedEntry(
            key="",
            type=_item_type(publication_types),
            fields=fields,
            source="medline",
            custom=_pmid_identifiers(pmid),
        ),
        [],
    )


def _xml_pmid(record: ET.Element) -> str:
    """The PubMed id from ``PubmedData/ArticleIdList``, the fallback location."""
    for identifier in _descendants(_child(record, "PubmedData"), "ArticleId"):
        if identifier.get("IdType", "").lower() == "pubmed":
            return _text(identifier)
    return ""


def _xml_authors(article: ET.Element | None) -> list[dict[str, str]]:
    """Every author of every ``AuthorList``, personal or collective."""
    names: list[dict[str, str]] = []
    for author_list in _children(article, "AuthorList"):
        for author in _children(author_list, "Author"):
            name = _xml_name(author)
            if name is not None:
                names.append(name)
    return names


def _xml_name(author: ET.Element) -> dict[str, str] | None:
    """One XML author as a CSL name; a ``CollectiveName`` becomes a literal."""
    collective = _text(_child(author, "CollectiveName"))
    family = _text(_child(author, "LastName"))
    if not family:
        return {"literal": collective} if collective else None
    name = {"family": family}
    given = _text(_child(author, "ForeName")) or _text(_child(author, "Initials"))
    if given:
        name["given"] = given
    suffix = _text(_child(author, "Suffix"))
    if suffix:
        name["suffix"] = suffix
    return name


def _xml_pages(article: ET.Element | None) -> str:
    """The page range from ``Pagination``, as one CSL page string."""
    pagination = _child(article, "Pagination")
    page = _text(_child(pagination, "MedlinePgn"))
    if page:
        return page
    start = _text(_child(pagination, "StartPage"))
    end = _text(_child(pagination, "EndPage"))
    if start and end:
        return f"{start}-{end}"
    return start


def _xml_issued(journal_issue: ET.Element | None) -> list[int] | None:
    """The publication date of a journal issue, at the precision PubMed gives it."""
    pub_date = _child(journal_issue, "PubDate")
    if pub_date is None:
        return None
    parts = _date_of(pub_date)
    if parts is not None:
        return parts
    return _date_parts_of(_text(_child(pub_date, "MedlineDate")))


def _xml_article_date(article: ET.Element | None) -> list[int] | None:
    """``ArticleDate``, PubMed's electronic date, when the issue carries no ``PubDate``."""
    for element in _children(article, "ArticleDate"):
        parts = _date_of(element)
        if parts is not None:
            return parts
    return None


def _date_of(element: ET.Element) -> list[int] | None:
    """A ``Year``/``Month``/``Day`` block as CSL date parts, ``None`` without a year."""
    year = _text(_child(element, "Year"))
    if not _is_year(year):
        return None
    parts = [int(year)]
    month = _month_of(_text(_child(element, "Month")))
    if month is not None:
        parts.append(month)
    day = _text(_child(element, "Day"))
    if len(parts) == 2 and day.isdigit() and 1 <= int(day) <= 31:
        parts.append(int(day))
    return parts


def _xml_abstract(article: ET.Element | None) -> str:
    """Every ``AbstractText`` of the article, one paragraph per text element."""
    paragraphs = [_text(element) for element in _descendants(article, "AbstractText")]
    return "\n".join(paragraph for paragraph in paragraphs if paragraph)


def _xml_doi(record: ET.Element, article: ET.Element | None) -> str:
    """The DOI from ``ELocationID``, else from ``PubmedData/ArticleIdList``."""
    for location in _descendants(article, "ELocationID"):
        if location.get("EIdType", "").lower() == "doi" and _text(location):
            return _text(location)
    for identifier in _descendants(_child(record, "PubmedData"), "ArticleId"):
        if identifier.get("IdType", "").lower() == "doi" and _text(identifier):
            return _text(identifier)
    return ""


def _local(tag: object) -> str:
    """An element's name without its namespace, so a namespaced file still matches."""
    return str(tag).rsplit("}", 1)[-1]


def _child(element: ET.Element | None, name: str) -> ET.Element | None:
    """The first child element with this local name."""
    if element is None:
        return None
    return next((child for child in element if _local(child.tag) == name), None)


def _children(element: ET.Element | None, name: str) -> list[ET.Element]:
    """Every direct child with this local name; empty when the element is absent."""
    if element is None:
        return []
    return [child for child in element if _local(child.tag) == name]


def _descendants(element: ET.Element | None, name: str) -> list[ET.Element]:
    """Every descendant with this local name, in document order."""
    if element is None:
        return []
    return [child for child in element.iter() if _local(child.tag) == name]


def _text(element: ET.Element | None) -> str:
    """An element's text with child markup flattened and whitespace collapsed."""
    if element is None:
        return ""
    parts = [part.strip() for part in element.itertext() if part.strip()]
    return _SPACES.sub(" ", " ".join(parts)).strip()
