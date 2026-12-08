"""The Zotero RDF vocabulary: which subject is a record and which property is which field.

Zotero writes each item as a typed node in its own export vocabulary (``z:itemType``) and
the Bibliontology, Dublin Core, FOAF, PRISM and link vocabularies for the citation data.
The mapping here reads the citation slice: title, creators, date, container, DOI and URL.
Attachments and notes are subjects too, but they are deliberately not records.
"""

from __future__ import annotations

import re
from pathlib import Path

from pyrefman.core.importing import ImportedEntry
from pyrefman.core.model import Reference

from .graph import Graph, Literal, Ref, Resource
from .namespaces import (
    BIBLIO,
    DC,
    DCTERMS,
    FOAF,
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

SURNAME = qname(FOAF, "surname")
GIVEN_NAME = qname(FOAF, "givenName")
FOAF_NAME = qname(FOAF, "name")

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

#: The RDF class Zotero writes for each item type, and the class it gives the container
#: the item is part of. ``None`` means Zotero writes no class there; a conference paper is
#: an example of an item with a container class and no class of its own.
_ITEM_CLASSES = {
    "artwork": (qname(BIBLIO, "Illustration"), None),
    "audioRecording": (qname(BIBLIO, "Recording"), None),
    "bill": (qname(BIBLIO, "Legislation"), None),
    "blogPost": (qname(BIBLIO, "Document"), qname(ZOTERO, "Blog")),
    "book": (qname(BIBLIO, "Book"), None),
    "bookSection": (qname(BIBLIO, "BookSection"), qname(BIBLIO, "Book")),
    "case": (qname(BIBLIO, "Document"), qname(BIBLIO, "CourtReporter")),
    "computerProgram": (qname(BIBLIO, "Data"), None),
    "conferencePaper": (None, qname(BIBLIO, "Journal")),
    "dataset": (None, None),
    "dictionaryEntry": (None, qname(BIBLIO, "Book")),
    "encyclopediaArticle": (None, qname(BIBLIO, "Book")),
    "film": (qname(BIBLIO, "MotionPicture"), None),
    "forumPost": (qname(BIBLIO, "Document"), qname(ZOTERO, "Forum")),
    "hearing": (qname(BIBLIO, "Report"), None),
    "interview": (qname(BIBLIO, "Interview"), None),
    "journalArticle": (qname(BIBLIO, "Article"), qname(BIBLIO, "Journal")),
    "letter": (qname(BIBLIO, "Letter"), None),
    "magazineArticle": (qname(BIBLIO, "Article"), qname(BIBLIO, "Periodical")),
    "manuscript": (qname(BIBLIO, "Manuscript"), None),
    "map": (qname(BIBLIO, "Image"), None),
    "newspaperArticle": (qname(BIBLIO, "Article"), qname(BIBLIO, "Newspaper")),
    "patent": (qname(BIBLIO, "Patent"), None),
    "podcast": (qname(BIBLIO, "Recording"), None),
    "presentation": (qname(BIBLIO, "ConferenceProceedings"), None),
    "radioBroadcast": (qname(BIBLIO, "Recording"), None),
    "report": (qname(BIBLIO, "Report"), None),
    "software": (qname(BIBLIO, "Data"), None),
    "song": (qname(BIBLIO, "Recording"), None),
    "speech": (qname(BIBLIO, "ConferenceProceedings"), None),
    "statute": (qname(BIBLIO, "Legislation"), None),
    "thesis": (qname(BIBLIO, "Thesis"), None),
    "tvBroadcast": (qname(BIBLIO, "Recording"), None),
    "videoRecording": (qname(BIBLIO, "Recording"), None),
    "webpage": (qname(BIBLIO, "Document"), qname(ZOTERO, "Website")),
}

#: A CSL name variable onto the property Zotero writes its creator list under.
_CREATOR_PROPERTIES = {
    "author": qname(BIBLIO, "authors"),
    "editor": qname(BIBLIO, "editors"),
    "translator": qname(BIBLIO, "translators"),
}

#: The item types that are subjects but never records of their own.
_NON_RECORDS = frozenset({"attachment", "note"})

#: CSL types onto the Zotero item type that names them at the start of an item. A type
#: without a Zotero counterpart is written as an article.
_ITEM_TYPES = {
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
        item_type = _literal(resource, ITEM_TYPE)
        if not item_type or item_type in _NON_RECORDS:
            continue
        position += 1
        title = _title(resource)
        if not title:
            warnings.append(f"item {position}: no title; skipped")
            continue
        fields: dict[str, object] = {"title": title}
        fields.update(_creators(resource, graph))
        issued = _issued(resource)
        if issued is not None:
            fields["issued"] = issued
        container = _container(resource, graph)
        fields.update(_container_fields(resource, container))
        fields.update(_identifier_fields(resource, container, graph))
        entries.append(ImportedEntry(key="", type=_csl_type(item_type, resource), fields=fields))
    warnings.extend(_attachment_warnings(graph))
    return entries, warnings


def _attachment_warnings(graph: Graph) -> list[str]:
    """Name every attachment the document references, without importing its file."""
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
        name = _name_literal(value.text)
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
    name = _person(target)
    return [name] if name is not None else []


def _person(resource: Resource) -> dict[str, str] | None:
    """A person subject as a CSL name, or ``None`` when it names nobody."""
    family = _literal(resource, SURNAME)
    given = _literal(resource, GIVEN_NAME)
    if family or given:
        parts: dict[str, str] = {}
        if family:
            parts["family"] = family
        if given:
            parts["given"] = given
        return parts
    name = _literal(resource, FOAF_NAME)
    if name:
        return {"literal": name}
    return None


def _name_literal(text: str) -> dict[str, str] | None:
    """A ``Family, Given`` literal as a CSL name; other text becomes a literal name."""
    value = text.strip()
    if not value:
        return None
    if "," in value:
        family, given = value.split(",", 1)
        parts = {"family": family.strip()}
        if given.strip():
            parts["given"] = given.strip()
        return parts
    return {"literal": value}


def _issued(resource: Resource) -> dict[str, list[list[int]]] | None:
    """The item's issued date as CSL date parts, from ``dc:date`` or ``dcterms:issued``."""
    for predicate in (DATE, ISSUED):
        text = _literal(resource, predicate)
        if text:
            parts = _date_parts(text)
            if parts:
                return {"date-parts": [parts]}
    return None


def _date_parts(text: str) -> list[int]:
    """The year, month and day of a Zotero date, whatever punctuation it uses."""
    parts = [int(piece) for piece in re.findall(r"\d+", text)][:3]
    return [part for part in parts if part]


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
        _identifier_text(value.text, fields)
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
        _identifier_text(text, fields)


def _identifier_text(text: str, fields: dict[str, str]) -> None:
    """A prefixed identifier literal, or a bare URL, onto its CSL field."""
    value = text.strip()
    for prefix, name in (("DOI ", "DOI"), ("ISSN ", "ISSN"), ("ISBN ", "ISBN")):
        if value.upper().startswith(prefix):
            identifier = value[len(prefix) :].strip()
            if identifier:
                fields.setdefault(name, identifier)
            return
    if value.startswith(("http://", "https://")):
        fields.setdefault("URL", value)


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


def document_from_references(references: list[Reference]) -> Graph:
    """Build the graph a Zotero RDF export writes, one item subject per reference.

    Parameters
    ----------
    references : list of Reference
        The records to write, in the order the library listed them.

    Returns
    -------
    Graph
        Subjects in document order: each item first, then the people, container and
        attachments it points at.
    """
    graph = Graph()
    for reference in references:
        _write_reference(graph, reference)
    return graph


def _write_reference(graph: Graph, reference: Reference) -> None:
    """Write one reference as an item, and the subjects its citation data points at."""
    fields = reference.fields
    item = graph.resource(_fresh_id(graph))
    zotero_type = _item_type(reference.type)
    _text(item, ITEM_TYPE, zotero_type)
    item_class, container_class = _ITEM_CLASSES.get(zotero_type, (None, None))
    if item_class is not None:
        item.types.add(item_class)
    _write_creators(graph, item, fields)
    _write_attachments(graph, item, reference)
    title = _field_text(fields, "title")
    if title:
        _text(item, TITLE, title)
    pages = _field_text(fields, "page")
    if pages:
        _text(item, PAGES, pages)
    issued = _date_text(fields.get("issued"))
    if issued:
        _text(item, DATE, issued)
    container = _write_container(graph, item, fields, container_class)
    _write_identifiers(container if container is not None else item, fields)
    _write_url(graph, item, fields)


def _write_creators(graph: Graph, item: Resource, fields: dict[str, object]) -> None:
    """Write each creator list the record carries as an ``rdf:Seq`` of people."""
    for variable, predicate in _CREATOR_PROPERTIES.items():
        names = fields.get(variable)
        if not isinstance(names, list):
            continue
        people: list[Resource] = []
        for name in names:
            if not isinstance(name, dict):
                continue
            person = _write_person(graph, name)
            if person is not None:
                people.append(person)
        if not people:
            continue
        sequence = graph.fresh()
        sequence.types.add(qname(RDF, "Seq"))
        for person in people:
            _link(sequence, LI, person)
        _link(item, predicate, sequence)


def _write_person(graph: Graph, name: dict[str, object]) -> Resource | None:
    """One CSL name as a FOAF person, or ``None`` when it names nobody."""
    family = _name_text(name, "family")
    given = _name_text(name, "given")
    literal = _name_text(name, "literal")
    if not (family or given or literal):
        return None
    person = graph.resource(_fresh_id(graph))
    person.types.add(qname(FOAF, "Person"))
    if family or given:
        if family:
            _text(person, SURNAME, family)
        if given:
            _text(person, GIVEN_NAME, given)
    else:
        _text(person, FOAF_NAME, literal)
    return person


def _write_attachments(graph: Graph, item: Resource, reference: Reference) -> None:
    """Write each attached file as an attachment subject the item links to."""
    for attachment in reference.attachments:
        target = graph.resource(_fresh_id(graph))
        target.types.add(ATTACHMENT)
        _text(target, ITEM_TYPE, "attachment")
        name = Path(attachment.path).name
        if name:
            _text(target, TITLE, name)
        if attachment.path:
            _reference(target, PATH, attachment.path)
        _link(item, LINK_LINK, target)


def _write_container(
    graph: Graph, item: Resource, fields: dict[str, object], container_class: str | None
) -> Resource | None:
    """Write the container a record is part of, and link the item to it."""
    title = _field_text(fields, "container-title")
    if not title:
        return None
    container = graph.resource(_fresh_id(graph))
    if container_class is not None:
        container.types.add(container_class)
    _text(container, TITLE, title)
    for name, predicate in (("volume", VOLUME), ("issue", NUMBER)):
        text = _field_text(fields, name)
        if text:
            _text(container, predicate, text)
    _link(item, IS_PART_OF, container)
    return container


def _write_identifiers(target: Resource, fields: dict[str, object]) -> None:
    """Write the DOI, ISBN and ISSN in the prefixed literal Zotero uses."""
    for name in ("DOI", "ISBN", "ISSN"):
        text = _field_text(fields, name)
        if text:
            _text(target, IDENTIFIER, f"{name} {text}")


def _write_url(graph: Graph, item: Resource, fields: dict[str, object]) -> None:
    """Write the URL as a ``dcterms:URI`` identifier, the shape Zotero gives one."""
    url = _field_text(fields, "URL")
    if not url:
        return
    term = graph.fresh()
    term.types.add(qname(DCTERMS, "URI"))
    _text(term, VALUE, url)
    _link(item, IDENTIFIER, term)


def _field_text(fields: dict[str, object], name: str) -> str:
    """A field as trimmed text, and empty when it holds nothing text-like."""
    value = fields.get(name)
    if not isinstance(value, str):
        return ""
    return value.strip()


def _name_text(name: dict[str, object], part: str) -> str:
    """One part of a CSL name as trimmed text."""
    value = name.get(part)
    if not isinstance(value, str):
        return ""
    return value.strip()


def _date_text(issued: object) -> str:
    """A CSL issued date as the ``YYYY-MM-DD`` text Zotero writes, at its precision."""
    if not isinstance(issued, dict):
        return ""
    parts = issued.get("date-parts")
    if not isinstance(parts, list) or not parts or not isinstance(parts[0], list):
        return ""
    numbers = [int(part) for part in parts[0] if isinstance(part, int) and part]
    if not numbers:
        return ""
    text = f"{numbers[0]:04d}"
    return text + "".join(f"-{number:02d}" for number in numbers[1:3])


def _fresh_id(graph: Graph) -> str:
    """An id for the next subject, the ``#item_N`` form Zotero writes for an item."""
    return f"#item_{len(graph.all()) + 1}"


def _item_type(csl_type: str) -> str:
    """The Zotero item type a CSL type is written as."""
    return _ITEM_TYPES.get(csl_type, "journalArticle")


def _text(resource: Resource, predicate: str, text: str) -> None:
    """Add one literal value to a subject."""
    resource.properties.setdefault(predicate, []).append(Literal(text=text))


def _link(resource: Resource, predicate: str, target: Resource) -> None:
    """Add one reference to another subject."""
    resource.properties.setdefault(predicate, []).append(Ref(id=target.id))


def _reference(resource: Resource, predicate: str, identifier: str) -> None:
    """Add one reference to a subject named by an identifier, such as a file path."""
    resource.properties.setdefault(predicate, []).append(Ref(id=identifier))
