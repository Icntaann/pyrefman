"""Unqualified Dublin Core: the fifteen elements, with no vocabulary beneath them.

A Dublin Core RDF export is deliberately plain: one subject per item, ``dc:title``,
``dc:creator``, ``dc:date`` and ``dc:identifier``. There is no item class and no
container subject, so the reader maps what the elements say and reports the rest.
"""

from __future__ import annotations

from pyrefman.core.importing import ImportedEntry

from .bibliontology import is_container
from .common import (
    date_parts,
    identifier_text,
    is_person,
    literal,
    name_from_literal,
    person_from,
)
from .graph import Graph, Literal, Ref, Resource
from .namespaces import DC, DCTERMS, local_name, namespace_of, qname

TITLE = qname(DC, "title")
CREATOR = qname(DC, "creator")
CONTRIBUTOR = qname(DC, "contributor")
DATE = qname(DC, "date")
IDENTIFIER = qname(DC, "identifier")
SOURCE = qname(DC, "source")

#: The unqualified Dublin Core elements this reader consumes.
_KNOWN = frozenset({TITLE, CREATOR, CONTRIBUTOR, DATE, IDENTIFIER, SOURCE})


def uses_dublin_core(graph: Graph) -> bool:
    """Say whether a document uses unqualified Dublin Core at all.

    Parameters
    ----------
    graph : Graph
        The parsed document.

    Returns
    -------
    bool
        ``True`` when a subject carries a property in the Dublin Core elements
        namespace. A document that only uses ``dcterms`` is not claimed here.
    """
    return any(namespace_of(name) == DC for resource in graph.all() for name in resource.properties)


def is_record(resource: Resource) -> bool:
    """Say whether a subject is a plain Dublin Core record.

    Parameters
    ----------
    resource : Resource
        One subject of the parsed document.

    Returns
    -------
    bool
        ``True`` when the subject carries a ``dc:title`` and names no person and no
        container that another vocabulary already owns.
    """
    if not literal(resource, TITLE) or is_person(resource):
        return False
    return not is_container(resource)


def entry_for(resource: Resource, graph: Graph) -> tuple[ImportedEntry | None, list[str]]:
    """Map one Dublin Core subject onto an entry.

    Parameters
    ----------
    resource : Resource
        A subject that :func:`is_record` accepts.
    graph : Graph
        The document, so a creator reference can be followed.

    Returns
    -------
    entry : ImportedEntry or None
        The record, or ``None`` when the subject carries no title.
    warnings : list of str
        The properties that were not mapped, named once for this record.
    """
    title = literal(resource, TITLE)
    if not title:
        return None, []
    fields: dict[str, object] = {"title": title}
    authors = _names(resource, CREATOR, graph)
    if authors:
        fields["author"] = authors
    issued = _issued(resource)
    if issued is not None:
        fields["issued"] = issued
    source = literal(resource, SOURCE)
    if source:
        fields["container-title"] = source
    for value in resource.properties.get(IDENTIFIER, []):
        if isinstance(value, Literal):
            identifier_text(value.text, fields)
    return ImportedEntry(key="", type="article", fields=fields), _unmapped(resource)


def _names(resource: Resource, predicate: str, graph: Graph) -> list[dict[str, str]]:
    """The people one Dublin Core property names, literal or through a person."""
    names: list[dict[str, str]] = []
    for value in resource.properties.get(predicate, []):
        if isinstance(value, Literal):
            name = name_from_literal(value.text)
        elif isinstance(value, Ref) and (target := graph.get(value.id)) is not None:
            name = person_from(target)
        else:
            name = None
        if name is not None:
            names.append(name)
    return names


def _issued(resource: Resource) -> dict[str, list[list[int]]] | None:
    """The work's ``dc:date`` as CSL date parts."""
    parts = date_parts(literal(resource, DATE))
    if not parts:
        return None
    return {"date-parts": [parts]}


def _unmapped(resource: Resource) -> list[str]:
    """Name the subject's Dublin Core properties this reader did not map."""
    names = sorted(
        {
            local_name(name)
            for name in resource.properties
            if namespace_of(name) in (DC, DCTERMS) and name not in _KNOWN
        }
    )
    if not names:
        return []
    return ["unmapped Dublin Core properties not imported: " + ", ".join(names)]
