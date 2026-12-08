"""The Bibliontology vocabulary: BIBO classes and the properties Zotero exports.

A Bibliontology export types every item with the bibliographic ontology (BIBO), writes
its creators through ``bibo:authorList`` and nests the journal or book it belongs to
through ``dcterms:isPartOf``. The reader maps that shape onto the same CSL fields the
Zotero reader fills.
"""

from __future__ import annotations

from pyrefman.core.importing import ImportedEntry

from .common import (
    date_parts,
    identifier_text,
    is_person,
    literal,
    name_from_literal,
    person_from,
    ref,
)
from .graph import Graph, Literal, Ref, Resource
from .namespaces import BIBLIO, BIBO, DC, DCTERMS, RDF, local_name, namespace_of, qname

TITLE = qname(DCTERMS, "title")
DC_TITLE = qname(DC, "title")
AUTHOR_LIST = qname(BIBO, "authorList")
CREATOR = qname(DCTERMS, "creator")
AUTHOR = qname(BIBO, "author")
ISSUED = qname(DCTERMS, "issued")
DATE = qname(DCTERMS, "date")
DC_DATE = qname(DC, "date")
IS_PART_OF = qname(DCTERMS, "isPartOf")
IDENTIFIER = qname(DCTERMS, "identifier")
DOI = qname(BIBO, "doi")
ISSN = qname(BIBO, "issn")
ISBN = qname(BIBO, "isbn")
URI = qname(BIBO, "uri")
PAGES = qname(BIBO, "pages")
VOLUME = qname(BIBO, "volume")
ISSUE = qname(BIBO, "issue")
LI = qname(RDF, "li")

#: The BIBO classes that carry a work, onto the CSL type they name.
_CSL_TYPES = {
    "AcademicArticle": "article-journal",
    "Article": "article",
    "AudioDocument": "song",
    "AudioVisualDocument": "motion_picture",
    "Book": "book",
    "BookSection": "chapter",
    "Document": "article",
    "Email": "personal_communication",
    "Film": "motion_picture",
    "Image": "graphic",
    "Interview": "interview",
    "LegalCaseDocument": "legal_case",
    "Letter": "personal_communication",
    "Manuscript": "manuscript",
    "Map": "map",
    "Note": "post",
    "Patent": "patent",
    "Report": "report",
    "Slideshow": "speech",
    "Statute": "legislation",
    "Thesis": "thesis",
    "Webpage": "webpage",
}

#: The BIBO classes that hold another work rather than being one themselves.
_CONTAINERS = frozenset(
    {
        "Code",
        "CourtReporter",
        "Dictionary",
        "EditedBook",
        "Encyclopedia",
        "Issue",
        "Journal",
        "Magazine",
        "Newspaper",
        "Proceedings",
        "Programme",
        "ReferenceSource",
        "Website",
        "Weblog",
    }
)

#: The properties this reader consumes; everything else on a record is reported.
_KNOWN = frozenset(
    {
        TITLE,
        DC_TITLE,
        AUTHOR_LIST,
        CREATOR,
        AUTHOR,
        ISSUED,
        DATE,
        DC_DATE,
        IS_PART_OF,
        IDENTIFIER,
        DOI,
        ISSN,
        ISBN,
        URI,
        PAGES,
        VOLUME,
        ISSUE,
    }
)

_VOCABULARIES = frozenset({BIBO, BIBLIO})


def uses_bibliontology(graph: Graph) -> bool:
    """Say whether a document uses the BIBO vocabulary.

    Parameters
    ----------
    graph : Graph
        The parsed document.

    Returns
    -------
    bool
        ``True`` when a subject carries a BIBO type or property.
    """
    for resource in graph.all():
        if any(namespace_of(name) in _VOCABULARIES for name in resource.types):
            return True
        if any(namespace_of(name) in _VOCABULARIES for name in resource.properties):
            return True
    return False


def is_container(resource: Resource) -> bool:
    """Say whether a subject holds another work rather than being a record.

    Parameters
    ----------
    resource : Resource
        One subject of the parsed document.

    Returns
    -------
    bool
        ``True`` for a journal, issue, edited book and the other container classes.
    """
    return any(_bibo_local(name) in _CONTAINERS for name in resource.types)


def is_record(resource: Resource) -> bool:
    """Say whether a subject is a work this reader should turn into a record.

    Parameters
    ----------
    resource : Resource
        One subject of the parsed document.

    Returns
    -------
    bool
        ``True`` when the subject has a title, is not a person and carries a BIBO work
        class or property rather than only a container class.
    """
    if not _title(resource) or is_person(resource) or is_container(resource):
        return False
    if any(_bibo_local(name) in _CSL_TYPES for name in resource.types):
        return True
    return any(namespace_of(name) in _VOCABULARIES for name in resource.properties)


def entry_for(resource: Resource, graph: Graph) -> tuple[ImportedEntry | None, list[str]]:
    """Map one Bibliontology work onto an entry.

    Parameters
    ----------
    resource : Resource
        A subject that :func:`is_record` accepts.
    graph : Graph
        The document, so creators and containers can be followed.

    Returns
    -------
    entry : ImportedEntry or None
        The record, or ``None`` when the subject carries no title.
    warnings : list of str
        The properties that were not mapped, named once for this record.
    """
    title = _title(resource)
    if not title:
        return None, []
    fields: dict[str, object] = {"title": title}
    authors = _creators(resource, graph)
    if authors:
        fields["author"] = authors
    issued = _issued(resource)
    if issued is not None:
        fields["issued"] = issued
    container = _container(resource, graph)
    _container_fields(resource, container, fields)
    _identifier_fields(resource, container, fields)
    entry = ImportedEntry(key="", type=_csl_type(resource), fields=fields)
    return entry, _unmapped(resource)


def _bibo_local(name: str) -> str:
    """The local part of a BIBO name, or an empty string for a foreign name."""
    if namespace_of(name) not in _VOCABULARIES:
        return ""
    return local_name(name)


def _title(resource: Resource) -> str:
    """The work's title, in the qualified or unqualified Dublin Core spelling."""
    return literal(resource, TITLE) or literal(resource, DC_TITLE)


def _csl_type(resource: Resource) -> str:
    """The CSL type the subject's BIBO class names, defaulting to ``article``."""
    for name in resource.types:
        mapped = _CSL_TYPES.get(_bibo_local(name))
        if mapped is not None:
            return mapped
    return "article"


def _creators(resource: Resource, graph: Graph) -> list[dict[str, str]]:
    """The work's creators, preferring the author list over the creator triples."""
    for predicate in (AUTHOR_LIST, CREATOR, AUTHOR):
        names: list[dict[str, str]] = []
        for value in resource.properties.get(predicate, []):
            names.extend(_names_of(value, graph))
        if names:
            return names
    return []


def _names_of(value: object, graph: Graph) -> list[dict[str, str]]:
    """The people one creator value names: a literal, a sequence or a person."""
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
    """The work's issued date as CSL date parts."""
    for predicate in (ISSUED, DATE, DC_DATE):
        text = literal(resource, predicate)
        if text:
            parts = date_parts(text)
            if parts:
                return {"date-parts": [parts]}
    return None


def _container(resource: Resource, graph: Graph) -> Resource | None:
    """The journal or book the work sits in, stepping through an issue."""
    target = _ref_resource(resource, IS_PART_OF, graph)
    while target is not None and "Issue" in {_bibo_local(name) for name in target.types}:
        deeper = _ref_resource(target, IS_PART_OF, graph)
        if deeper is None:
            break
        target = deeper
    return target


def _container_fields(
    resource: Resource, container: Resource | None, fields: dict[str, object]
) -> None:
    """Add the container title, volume, issue and the work's pages."""
    if container is not None:
        title = _title(container)
        if title:
            fields["container-title"] = title
    for source in (container, resource):
        if source is None:
            continue
        volume = literal(source, VOLUME)
        if volume and "volume" not in fields:
            fields["volume"] = volume
        issue = literal(source, ISSUE)
        if issue and "issue" not in fields:
            fields["issue"] = issue
    pages = literal(resource, PAGES)
    if pages:
        fields["page"] = pages


def _identifier_fields(
    resource: Resource, container: Resource | None, fields: dict[str, object]
) -> None:
    """Add the DOI, ISSN, ISBN and URL the work or its container carries."""
    typed = ((DOI, "DOI"), (ISSN, "ISSN"), (ISBN, "ISBN"), (URI, "URL"))
    for source in (resource, container):
        if source is None:
            continue
        for predicate, name in typed:
            text = literal(source, predicate)
            if text:
                fields.setdefault(name, text)
        for value in source.properties.get(IDENTIFIER, []):
            if isinstance(value, Literal):
                identifier_text(value.text, fields)


def _unmapped(resource: Resource) -> list[str]:
    """Name the record's properties this reader did not map, once per record."""
    names = sorted(
        {
            local_name(name)
            for name in resource.properties
            if namespace_of(name) in _VOCABULARIES | {DCTERMS, DC} and name not in _KNOWN
        }
    )
    if not names:
        return []
    return ["unmapped Bibliontology properties not imported: " + ", ".join(names)]


def _ref_resource(resource: Resource, predicate: str, graph: Graph) -> Resource | None:
    """The subject a property points at, or ``None`` when it points nowhere."""
    reference = ref(resource, predicate)
    if reference is None:
        return None
    return graph.get(reference.id)
