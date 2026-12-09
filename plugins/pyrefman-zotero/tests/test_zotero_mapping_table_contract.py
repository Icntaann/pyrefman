"""The Zotero metadata tables as agreed.

Frozen once from Zotero's schema (``system-107.sql``) and the CSL 1.0.2 vocabulary, so a
row that changes in :mod:`pyrefman_zotero.mapping` fails here. That is the point: a table
edit is a contract edit and must show up in the diff. The RDF importer and the library
reader share these tables, so one edit here is one behaviour change in both.
"""

from __future__ import annotations

from pyrefman_zotero.mapping import (
    ACCESS_DATE,
    CREATOR_TYPES,
    DATE_FIELDS,
    FALLBACK_CREATOR,
    FALLBACK_TYPE,
    FIELDS,
    ITEM_TYPES,
    NON_RECORDS,
    UNMAPPED_FIELDS,
)


def test_the_item_type_table_is_the_agreed_mapping() -> None:
    assert dict(ITEM_TYPES) == {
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


def test_the_non_record_and_fallback_types_are_as_agreed() -> None:
    assert set(NON_RECORDS) == {"note", "attachment", "annotation"}
    assert FALLBACK_TYPE == "article"


def test_the_creator_type_table_is_the_agreed_mapping() -> None:
    assert dict(CREATOR_TYPES) == {
        "author": "author",
        "editor": "editor",
        "translator": "translator",
    }
    assert FALLBACK_CREATOR == "contributor"


def test_the_field_table_is_the_agreed_mapping() -> None:
    assert dict(FIELDS) == {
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


def test_the_date_fields_are_the_agreed_names() -> None:
    assert list(DATE_FIELDS) == ["date", "issueDate", "dateDecided", "dateEnacted"]
    assert ACCESS_DATE == "accessDate"


def test_the_unmapped_field_table_is_the_agreed_set() -> None:
    assert set(UNMAPPED_FIELDS) == {
        "extra",
        "code",
        "assignee",
        "system",
        "programmingLanguage",
        "filingDate",
    }
