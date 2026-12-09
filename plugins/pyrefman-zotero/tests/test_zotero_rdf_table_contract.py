"""The Zotero RDF tables as agreed.

Frozen once from the source, so a row that changes there fails here. That is the
point: a table edit is a contract edit and must show up in the diff.
"""

from __future__ import annotations

from pyrefman_zotero.zotero import (
    _CREATOR_PROPERTIES,
    _CSL_TYPES,
    _ITEM_CLASSES,
    _ITEM_TYPES,
    CREATOR_LISTS,
)


def test_the_item_type_table_is_the_agreed_mapping() -> None:
    assert dict(_CSL_TYPES) == {
        "artwork": "graphic",
        "audioRecording": "song",
        "bill": "legislation",
        "blogPost": "post",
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
        "hearing": "legislation",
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


def test_the_export_item_type_table_is_the_agreed_mapping() -> None:
    assert dict(_ITEM_TYPES) == {
        "article": "journalArticle",
        "article-journal": "journalArticle",
        "article-magazine": "magazineArticle",
        "article-newspaper": "newspaperArticle",
        "book": "book",
        "broadcast": "podcast",
        "chapter": "bookSection",
        "dataset": "dataset",
        "entry-dictionary": "dictionaryEntry",
        "entry-encyclopedia": "encyclopediaArticle",
        "graphic": "artwork",
        "interview": "interview",
        "legal_case": "case",
        "legislation": "statute",
        "manuscript": "manuscript",
        "map": "map",
        "motion_picture": "film",
        "paper-conference": "conferencePaper",
        "patent": "patent",
        "personal_communication": "letter",
        "post": "blogPost",
        "report": "report",
        "software": "computerProgram",
        "song": "audioRecording",
        "speech": "presentation",
        "thesis": "thesis",
        "webpage": "webpage",
    }


def test_the_creator_list_table_is_the_agreed_mapping() -> None:
    assert dict(CREATOR_LISTS) == {
        "{http://purl.org/net/biblio#}authors": "author",
        "{http://purl.org/net/biblio#}editors": "editor",
        "{http://purl.org/net/biblio#}translators": "translator",
        "{http://www.zotero.org/namespaces/export#}authors": "author",
        "{http://www.zotero.org/namespaces/export#}editors": "editor",
        "{http://www.zotero.org/namespaces/export#}translators": "translator",
    }


def test_the_creator_property_table_is_the_agreed_mapping() -> None:
    assert dict(_CREATOR_PROPERTIES) == {
        "author": "{http://purl.org/net/biblio#}authors",
        "editor": "{http://purl.org/net/biblio#}editors",
        "translator": "{http://purl.org/net/biblio#}translators",
    }


def test_the_item_class_table_is_the_agreed_mapping() -> None:
    assert {k: list(v) for k, v in _ITEM_CLASSES.items()} == {
        "artwork": ["{http://purl.org/net/biblio#}Illustration", None],
        "audioRecording": ["{http://purl.org/net/biblio#}Recording", None],
        "bill": ["{http://purl.org/net/biblio#}Legislation", None],
        "blogPost": [
            "{http://purl.org/net/biblio#}Document",
            "{http://www.zotero.org/namespaces/export#}Blog",
        ],
        "book": ["{http://purl.org/net/biblio#}Book", None],
        "bookSection": [
            "{http://purl.org/net/biblio#}BookSection",
            "{http://purl.org/net/biblio#}Book",
        ],
        "case": [
            "{http://purl.org/net/biblio#}Document",
            "{http://purl.org/net/biblio#}CourtReporter",
        ],
        "computerProgram": ["{http://purl.org/net/biblio#}Data", None],
        "conferencePaper": [None, "{http://purl.org/net/biblio#}Journal"],
        "dataset": [None, None],
        "dictionaryEntry": [None, "{http://purl.org/net/biblio#}Book"],
        "encyclopediaArticle": [None, "{http://purl.org/net/biblio#}Book"],
        "film": ["{http://purl.org/net/biblio#}MotionPicture", None],
        "forumPost": [
            "{http://purl.org/net/biblio#}Document",
            "{http://www.zotero.org/namespaces/export#}Forum",
        ],
        "hearing": ["{http://purl.org/net/biblio#}Report", None],
        "interview": ["{http://purl.org/net/biblio#}Interview", None],
        "journalArticle": [
            "{http://purl.org/net/biblio#}Article",
            "{http://purl.org/net/biblio#}Journal",
        ],
        "letter": ["{http://purl.org/net/biblio#}Letter", None],
        "magazineArticle": [
            "{http://purl.org/net/biblio#}Article",
            "{http://purl.org/net/biblio#}Periodical",
        ],
        "manuscript": ["{http://purl.org/net/biblio#}Manuscript", None],
        "map": ["{http://purl.org/net/biblio#}Image", None],
        "newspaperArticle": [
            "{http://purl.org/net/biblio#}Article",
            "{http://purl.org/net/biblio#}Newspaper",
        ],
        "patent": ["{http://purl.org/net/biblio#}Patent", None],
        "podcast": ["{http://purl.org/net/biblio#}Recording", None],
        "presentation": ["{http://purl.org/net/biblio#}ConferenceProceedings", None],
        "radioBroadcast": ["{http://purl.org/net/biblio#}Recording", None],
        "report": ["{http://purl.org/net/biblio#}Report", None],
        "software": ["{http://purl.org/net/biblio#}Data", None],
        "song": ["{http://purl.org/net/biblio#}Recording", None],
        "speech": ["{http://purl.org/net/biblio#}ConferenceProceedings", None],
        "statute": ["{http://purl.org/net/biblio#}Legislation", None],
        "thesis": ["{http://purl.org/net/biblio#}Thesis", None],
        "tvBroadcast": ["{http://purl.org/net/biblio#}Recording", None],
        "videoRecording": ["{http://purl.org/net/biblio#}Recording", None],
        "webpage": [
            "{http://purl.org/net/biblio#}Document",
            "{http://www.zotero.org/namespaces/export#}Website",
        ],
    }
