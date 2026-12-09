"""Zotero's vocabulary onto CSL: item types, fields, creators and dates.

The RDF importer and the library reader answer the same question over two different
surfaces — a ``zotero.sqlite`` and an exported ``.rdf`` file — so the tables that decide
what a Zotero item *means* live here, once. A row added here changes both readers, which
is the point: one change should never fix only half of Zotero.

The names are Zotero's (``system-107.sql`` seed rows and the ``*Combined`` tables a live
database queries); the targets are CSL 1.0.2 as this repository spells it. Two rows that
the shipped RDF table spelled differently are deliberate: a bill is a ``bill`` and a
hearing is a ``hearing``, both CSL types, rather than the ``legislation`` they used to
share; and a blog post is ``post-weblog``, which is what CSL calls it.
"""

from __future__ import annotations

import re
from collections.abc import Iterator

#: Zotero item types onto CSL types. A name outside this table is an article, and the
#: reader names it in the report once per library instead of dropping the item.
ITEM_TYPES = {
    "artwork": "graphic",
    "audioRecording": "song",
    "bill": "bill",
    "blogPost": "post-weblog",
    "book": "book",
    "bookSection": "chapter",
    "case": "legal_case",
    "computerProgram": "software",
    "conferencePaper": "paper-conference",
    "dataset": "dataset",
    "dictionaryEntry": "entry-dictionary",
    "document": "document",
    "email": "personal_communication",
    "encyclopediaArticle": "entry-encyclopedia",
    "film": "motion_picture",
    "forumPost": "post",
    "hearing": "hearing",
    "instantMessage": "personal_communication",
    "interview": "interview",
    "journalArticle": "article-journal",
    "letter": "personal_communication",
    "magazineArticle": "article-magazine",
    "manuscript": "manuscript",
    "map": "map",
    "newspaperArticle": "article-newspaper",
    "patent": "patent",
    "podcast": "broadcast",
    "presentation": "speech",
    "radioBroadcast": "broadcast",
    "report": "report",
    "statute": "legislation",
    "thesis": "thesis",
    "tvBroadcast": "broadcast",
    "videoRecording": "motion_picture",
    "webpage": "webpage",
}

#: The item types that are an item's children rather than bibliography. They carry no
#: bibliographic record of their own, so a reader hands them to the pass that owns files
#: and notes instead of counting them as skipped.
NON_RECORDS = frozenset({"note", "attachment", "annotation"})

#: The CSL type an item type outside :data:`ITEM_TYPES` becomes.
FALLBACK_TYPE = "article"

#: Zotero creator types onto the CSL name variables they fill. Any other creator type
#: becomes a contributor and is named in the report.
CREATOR_TYPES = {
    "author": "author",
    "editor": "editor",
    "translator": "translator",
}

#: The CSL name variable a creator type outside :data:`CREATOR_TYPES` fills.
FALLBACK_CREATOR = "contributor"

#: The Zotero fields that hold a date Zotero parses as free text, all of which become
#: ``issued``: the item's date and the three type-specific dates that replace it.
DATE_FIELDS = ("date", "issueDate", "dateDecided", "dateEnacted")

#: The field that records when a work was consulted, which CSL names ``accessed``.
ACCESS_DATE = "accessDate"

#: Zotero field names onto CSL fields, keyed on the specific name a database stores. The
#: base names in ``baseFieldMappings`` are only how Zotero resolves one, so several names
#: here share a target: a case stores ``caseName`` where a journal article stores
#: ``title``, and both are a record's title.
FIELDS = {
    "title": "title",
    "caseName": "title",
    "nameOfAct": "title",
    "subject": "title",
    "shortTitle": "title-short",
    "abstractNote": "abstract",
    "language": "language",
    "rights": "license",
    "publicationTitle": "container-title",
    "bookTitle": "container-title",
    "proceedingsTitle": "container-title",
    "websiteTitle": "container-title",
    "forumTitle": "container-title",
    "blogTitle": "container-title",
    "encyclopediaTitle": "container-title",
    "dictionaryTitle": "container-title",
    "programTitle": "container-title",
    "reporter": "container-title",
    "journalAbbreviation": "container-title-short",
    "series": "collection-title",
    "seriesTitle": "collection-title",
    "seriesText": "collection-title",
    "seriesNumber": "collection-number",
    "conferenceName": "event-title",
    "meetingName": "event-title",
    "publisher": "publisher",
    "university": "publisher",
    "institution": "publisher",
    "company": "publisher",
    "distributor": "publisher",
    "label": "publisher",
    "studio": "publisher",
    "network": "publisher",
    "place": "publisher-place",
    "volume": "volume",
    "codeVolume": "volume",
    "reporterVolume": "volume",
    "issue": "issue",
    "episodeNumber": "issue",
    "pages": "page",
    "firstPage": "page",
    "codePages": "page",
    "number": "number",
    "patentNumber": "number",
    "reportNumber": "number",
    "billNumber": "number",
    "docketNumber": "number",
    "documentNumber": "number",
    "publicLawNumber": "number",
    "codeNumber": "number",
    "applicationNumber": "number",
    "numberOfVolumes": "number-of-volumes",
    "numPages": "number-of-pages",
    "edition": "edition",
    "DOI": "DOI",
    "ISBN": "ISBN",
    "ISSN": "ISSN",
    "url": "URL",
    "callNumber": "call-number",
    "libraryCatalog": "source",
    "archive": "archive",
    "versionNumber": "version",
    "type": "genre",
    "genre": "genre",
    "thesisType": "genre",
    "reportType": "genre",
    "letterType": "genre",
    "manuscriptType": "genre",
    "mapType": "genre",
    "websiteType": "genre",
    "postType": "genre",
    "presentationType": "genre",
    "medium": "medium",
    "artworkMedium": "medium",
    "videoRecordingFormat": "medium",
    "interviewMedium": "medium",
    "audioRecordingFormat": "medium",
    "audioFileType": "medium",
    "court": "authority",
    "legislativeBody": "authority",
    "issuingAuthority": "authority",
    "legalStatus": "status",
    "history": "references",
    "references": "references",
    "priorityNumbers": "references",
    "section": "section",
    "session": "section",
    "committee": "section",
    "scale": "scale",
    "artworkSize": "dimensions",
    "runningTime": "dimensions",
    "country": "jurisdiction",
    "archiveLocation": "archive_location",
}

#: Zotero fields that deliberately have no CSL counterpart. A value in one is not
#: imported, and a reader names it in the report once per library. ``extra`` carries
#: citeproc-js overrides such as ``type:``, which would fight the record's own type.
UNMAPPED_FIELDS = frozenset(
    {"extra", "code", "assignee", "system", "programmingLanguage", "filingDate"}
)

_MONTHS = (
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
)

_MONTH_NUMBERS = {name: number for number, name in enumerate(_MONTHS, start=1)}
_MONTH_NUMBERS.update(
    {name[:3]: number for name, number in _MONTH_NUMBERS.items() if name != "may"}
)

_RANGE = re.compile(r"^\s*(-?\d{4})/(\d{4})\s*$")
_DASH_RANGE = re.compile(r"^\s*(-?\d{4})-(\d{4})\s*$")
_ISO = re.compile(r"^\s*(-?\d{4})(?:-(\d{1,2}))?(?:-(\d{1,2}))?")
_MONTH = re.compile(r"\b(" + "|".join(_MONTH_NUMBERS) + r")\b", re.IGNORECASE)
_YEAR = re.compile(r"\b(\d{4})\b")
_DAY_BEFORE = re.compile(r"(?<!\d)(\d{1,2})\s*[.,]?\s*$")
_DAY_AFTER = re.compile(r"^\s*[.,]?\s*(\d{1,2})\b")


def date_parts(text: str) -> list[list[int]]:
    """Read one of Zotero's date strings as CSL date parts.

    Zotero stores a date as the free text its user typed and parses it with its own
    locale-aware parser. This reads the shapes that parse the same way in every locale,
    in a fixed order so that a shape which carries a month name is not mistaken for one
    that only carries a year.

    Two four-digit years joined by a slash or a dash are a range. Within a single date a
    part that CSL cannot hold — a month outside 1–12, a day outside 1–31 — is not read at
    all: the invalid part and anything that depends on it are dropped, so ``2010-13`` is
    the year 2010 rather than the thirteenth month of it.

    Parameters
    ----------
    text : str
        A date as Zotero stores it: ``2020-05-14``, ``June 26, 2010``, ``26 June 2010``,
        ``2015``, an EDTF range such as ``2021/2026`` or ``2021-2026``, or anything else.

    Returns
    -------
    list of list of int
        CSL date parts. One ``[year, month, day]`` list with the parts the text did not
        carry dropped, two one-part lists for a range, or an empty list when the text is
        not a date this reads. An empty result means the record gets no date; it is never
        a guess between, say, January 1968 and the first of January 1968.
    """
    stripped = text.strip()
    if not stripped:
        return []
    span = _RANGE.match(stripped)
    if span is not None:
        return [[int(span.group(1))], [int(span.group(2))]]
    span = _DASH_RANGE.match(stripped)
    if span is not None:
        return [[int(span.group(1))], [int(span.group(2))]]
    iso = _ISO.match(stripped)
    if iso is not None:
        return [_validated(int(part) for part in iso.groups() if part is not None)]
    month = _MONTH.search(stripped)
    if month is not None:
        year = _YEAR.search(stripped)
        if year is None:
            return []
        parts = [int(year.group(1)), _MONTH_NUMBERS[month.group(1).lower()]]
        day = _adjacent_day(stripped, month)
        if day is not None:
            parts.append(day)
        return [parts]
    year = _YEAR.search(stripped)
    if year is not None:
        return [[int(year.group(1))]]
    return []


def _validated(parts: Iterator[int]) -> list[int]:
    """A year with the month and day CSL can hold, dropping the rest."""
    numbers = list(parts)
    year = numbers[0]
    if len(numbers) < 2 or not 1 <= numbers[1] <= 12:
        return [year]
    if len(numbers) < 3 or not 1 <= numbers[2] <= 31:
        return [year, numbers[1]]
    return [year, numbers[1], numbers[2]]


def _adjacent_day(text: str, month: re.Match[str]) -> int | None:
    """The day number written next to a month name, on either side of it."""
    after = _DAY_AFTER.match(text[month.end() :])
    if after is not None:
        return _day(int(after.group(1)))
    before = _DAY_BEFORE.search(text[: month.start()])
    if before is not None:
        return _day(int(before.group(1)))
    return None


def _day(number: int) -> int | None:
    """The number as a day of the month, or ``None`` when no month has that day."""
    return number if 1 <= number <= 31 else None
