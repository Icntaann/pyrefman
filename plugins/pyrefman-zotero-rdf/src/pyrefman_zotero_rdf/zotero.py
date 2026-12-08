"""The Zotero RDF vocabulary: which subject is a record and which property is which field.

Zotero writes each item as a typed node in its own export vocabulary (``z:itemType``) and
the Bibliontology, Dublin Core, FOAF, PRISM and link vocabularies for the citation data.
The mapping here reads the citation slice: title, creators, date, container, DOI and URL.
Attachments and notes are subjects too, but they are deliberately not records.
"""

from __future__ import annotations

from pyrefman.core.importing import ImportedEntry

from .common import date_parts, identifier_text, name_from_literal, person_from
from .graph import Graph, Literal, Ref, Resource
from .namespaces import (
    BIBLIO,
    DC,
    DCTERMS,
    LINK,
    PRISM,
    RDF,
    ZOTERO,
    namespace_of,
    qname,
)

#: The Zotero item type, which decides a record's CSL type.
ITEM_TYPE = qname(ZOTERO, "itemType")
#: A derived title Zotero writes when the item has none of its own, such as a letter.
DISPLAY_TITLE = qname(ZOTERO, "displayTitle")
#: The relative path of an attachment's file.
PATH = qname(ZOTERO, "path")
#: The class Zotero gives an attachment subject.
ATTACHMENT = qname(ZOTERO, "Attachment")
#: The link from an item to its attachment.
LINK_LINK = qname(LINK, "link")

TITLE = qname(DC, "title")
DATE = qname(DC, "date")
IDENTIFIER = qname(DC, "identifier")

ISSUED = qname(DCTERMS, "issued")
IS_PART_OF = qname(DCTERMS, "isPartOf")

VALUE = qname(RDF, "value")
#: One item of an RDF sequence, which is how Zotero writes a creator list.
LI = qname(RDF, "li")

PAGES = qname(BIBLIO, "pages")
#: A section inside a book, which the export inserts between the item and the book.
PART = qname(BIBLIO, "Part")
VOLUME = qname(PRISM, "volume")
NUMBER = qname(PRISM, "number")

#: A creator list's property onto the CSL name variable it fills.
CREATOR_LISTS = {
    qname(BIBLIO, "authors"): "author",
    qname(BIBLIO, "editors"): "editor",
    qname(BIBLIO, "translators"): "translator",
    qname(ZOTERO, "authors"): "author",
    qname(ZOTERO, "editors"): "editor",
    qname(ZOTERO, "translators"): "translator",
}

#: Zotero item types onto CSL types. An item type outside this table is an article.
_CSL_TYPES = {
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

#: The item types that are subjects but never records of their own.
_NON_RECORDS = frozenset({"attachment", "note"})


def uses_zotero_namespace(graph: Graph) -> bool:
    """Say whether a document uses the Zotero export vocabulary at all.

    A Zotero export declares the ``http://www.zotero.org/namespaces/export#`` namespace and
    puts an ``itemType`` on every item. A different RDF vocabulary, such as BIBFRAME, does
    not, so this is what separates a Zotero document from a foreign one.

    Parameters
    ----------
    graph : Graph
        The parsed document.

    Returns
    -------
    bool
        ``True`` when a subject carries a Zotero type or property; ``False`` otherwise.
    """
    for resource in graph.all():
        if any(namespace_of(name) == ZOTERO for name in resource.types):
            return True
        if any(namespace_of(name) == ZOTERO for name in resource.properties):
            return True
    return False


def is_item(resource: Resource) -> bool:
    """Say whether a subject carries a Zotero item type.

    Parameters
    ----------
    resource : Resource
        One subject of the parsed document.

    Returns
    -------
    bool
        ``True`` for an item, including an attachment or a note, which the reader names
        but does not import.
    """
    return bool(_literal(resource, ITEM_TYPE))


def entries_from_graph(graph: Graph) -> tuple[list[ImportedEntry], list[str]]:
    """Turn the items of a Zotero RDF graph into entries the core can take.

    Parameters
    ----------
    graph : Graph
        A document that uses the Zotero export vocabulary.

    Returns
    -------
    entries : list of ImportedEntry
        One per item that carries a title, in document order. ``key`` is empty: Zotero
        RDF writes no citation key, and the manager derives one.
    warnings : list of str
        What was skipped, guessed or left out, without a file name.
        :meth:`ZoteroRdfImporter.load` prefixes each line with the file it read.
    """
    entries: list[ImportedEntry] = []
    warnings: list[str] = []
    position = 0
    for resource in graph.all():
        if not is_item(resource):
            continue
        position += 1
        entry, notes = entry_from_resource(resource, graph, position)
        if entry is not None:
            entries.append(entry)
        warnings.extend(notes)
    warnings.extend(attachment_warnings(graph))
    return entries, warnings


def entry_from_resource(
    resource: Resource, graph: Graph, position: int
) -> tuple[ImportedEntry | None, list[str]]:
    """Map one Zotero item subject onto an entry.

    Parameters
    ----------
    resource : Resource
        A subject that carries a Zotero item type.
    graph : Graph
        The document, so a creator list or container can be followed.
    position : int
        The item's place among the document's items, used in a report line.

    Returns
    -------
    entry : ImportedEntry or None
        The record, or ``None`` for an attachment, a note or an item without a title.
    warnings : list of str
        Why the item was skipped, or what it left out, without a file name.
    """
    item_type = _literal(resource, ITEM_TYPE)
    if not item_type or item_type in _NON_RECORDS:
        return None, []
    title = _title(resource)
    if not title:
        return None, [f"item {position}: no title; skipped"]
    fields: dict[str, object] = {"title": title}
    fields.update(_creators(resource, graph))
    issued = _issued(resource)
    if issued is not None:
        fields["issued"] = issued
    container = _container(resource, graph)
    fields.update(_container_fields(resource, container))
    fields.update(_identifier_fields(resource, container, graph))
    return (
        ImportedEntry(key="", type=_csl_type(item_type, resource), fields=fields),
        [],
    )


def attachment_warnings(graph: Graph) -> list[str]:
    """Name every attachment the document references, without importing its file.

    Parameters
    ----------
    graph : Graph
        The parsed document.

    Returns
    -------
    list of str
        One report line per attachment, with its title and path when it has one.
    """
    candidates: list[Resource] = []
    for resource in graph.all():
        if _is_attachment(resource):
            candidates.append(resource)
        for value in resource.properties.get(LINK_LINK, []):
            if not isinstance(value, Ref):
                continue
            target = graph.get(value.id)
            if target is not None and _is_attachment(target):
                candidates.append(target)
    seen: set[str] = set()
    lines: list[str] = []
    for resource in candidates:
        if resource.id in seen:
            continue
        seen.add(resource.id)
        name = _literal(resource, TITLE) or _path_text(resource) or resource.id
        path = _path_text(resource)
        line = f"attachment not imported: {name}"
        if path and path != name:
            line += f" ({path})"
        lines.append(line)
    return lines


def _is_attachment(resource: Resource) -> bool:
    """Whether a subject is an attachment rather than a record."""
    return _literal(resource, ITEM_TYPE) == "attachment" or ATTACHMENT in resource.types


def _path_text(resource: Resource) -> str:
    """The relative file path Zotero wrote for an attachment."""
    for value in resource.properties.get(PATH, []):
        text = value.text.strip() if isinstance(value, Literal) else value.id
        if text:
            return text
    return ""


def _csl_type(item_type: str, resource: Resource) -> str:
    """The CSL type an item type names, falling back to the item's RDF class."""
    mapped = _CSL_TYPES.get(item_type)
    if mapped is not None:
        return mapped
    if qname(BIBLIO, "Book") in resource.types:
        return "book"
    if qname(BIBLIO, "BookSection") in resource.types:
        return "chapter"
    if qname(BIBLIO, "Thesis") in resource.types:
        return "thesis"
    if qname(BIBLIO, "Report") in resource.types:
        return "report"
    if qname(BIBLIO, "Patent") in resource.types:
        return "patent"
    return "article"


def _creators(resource: Resource, graph: Graph) -> dict[str, object]:
    """Read every creator list the item carries onto its CSL name variables."""
    fields: dict[str, object] = {}
    for predicate, variable in CREATOR_LISTS.items():
        names: list[dict[str, str]] = []
        for value in resource.properties.get(predicate, []):
            names.extend(_names_of(value, graph))
        if names:
            fields[variable] = names
    return fields


def _names_of(value: object, graph: Graph) -> list[dict[str, str]]:
    """The people one creator value names: a literal, a person or a creator list."""
    if isinstance(value, Literal):
        name = name_from_literal(value.text)
        return [name] if name is not None else []
    if not isinstance(value, Ref):
        return []
    target = graph.get(value.id)
    if target is None:
        return []
    sequence = target.properties.get(LI, [])
    if sequence:
        names: list[dict[str, str]] = []
        for item in sequence:
            names.extend(_names_of(item, graph))
        return names
    name = person_from(target)
    return [name] if name is not None else []


def _issued(resource: Resource) -> dict[str, list[list[int]]] | None:
    """The item's issued date as CSL date parts, from ``dc:date`` or ``dcterms:issued``."""
    for predicate in (DATE, ISSUED):
        text = _literal(resource, predicate)
        if text:
            parts = date_parts(text)
            if parts:
                return {"date-parts": [parts]}
    return None


def _container(resource: Resource, graph: Graph) -> Resource | None:
    """The subject the item is part of, stepping through a book section to its book."""
    target = _ref_resource(resource, IS_PART_OF, graph)
    if target is not None and PART in target.types:
        deeper = _ref_resource(target, IS_PART_OF, graph)
        if deeper is not None:
            return deeper
    return target


def _container_fields(resource: Resource, container: Resource | None) -> dict[str, str]:
    """The container title, volume and issue, and the pages the item sits on."""
    fields: dict[str, str] = {}
    if container is not None:
        title = _literal(container, TITLE)
        if title:
            fields["container-title"] = title
    for source in (container, resource):
        if source is None:
            continue
        volume = _literal(source, VOLUME)
        if volume and "volume" not in fields:
            fields["volume"] = volume
        issue = _literal(source, NUMBER)
        if issue and "issue" not in fields:
            fields["issue"] = issue
    pages = _literal(resource, PAGES)
    if pages:
        fields["page"] = pages
    return fields


def _identifier_fields(
    resource: Resource, container: Resource | None, graph: Graph
) -> dict[str, str]:
    """The DOI, ISBN, ISSN and URL attached to the item or its container."""
    fields: dict[str, str] = {}
    for source in (resource, container):
        if source is None:
            continue
        for value in source.properties.get(IDENTIFIER, []):
            _identifier_into(value, graph, fields)
    return fields


def _identifier_into(value: object, graph: Graph, fields: dict[str, str]) -> None:
    """Read one ``dc:identifier`` value into the field it names, if any."""
    if isinstance(value, Literal):
        identifier_text(value.text, fields)
        return
    if not isinstance(value, Ref):
        return
    target = graph.get(value.id)
    if target is None:
        if value.id.startswith(("http://", "https://")):
            fields.setdefault("URL", value.id)
        return
    text = _literal(target, VALUE)
    if text:
        identifier_text(text, fields)


def _ref_resource(resource: Resource, predicate: str, graph: Graph) -> Resource | None:
    """The subject a property points at, or ``None`` when it points nowhere."""
    reference = _ref(resource, predicate)
    if reference is None:
        return None
    return graph.get(reference.id)


def _title(resource: Resource) -> str:
    """The item's own title, or the display title Zotero derives for a letter."""
    return _literal(resource, TITLE) or _literal(resource, DISPLAY_TITLE)


def _literal(resource: Resource, predicate: str) -> str:
    """The first non-empty literal value of a property, trimmed."""
    for value in resource.properties.get(predicate, []):
        if isinstance(value, Literal):
            text = value.text.strip()
            if text:
                return text
    return ""


def _ref(resource: Resource, predicate: str) -> Ref | None:
    """The first resource reference of a property."""
    for value in resource.properties.get(predicate, []):
        if isinstance(value, Ref):
            return value
    return None
