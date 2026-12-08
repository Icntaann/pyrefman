"""A small, vocabulary-neutral RDF/XML graph.

RDF/XML is a syntax, not a schema: one subject can be a typed node or an
``rdf:Description``, a property value can be a literal, a URI or a nested node, and a
creator list is an ``rdf:Seq`` of references. Parsing that into subjects and their values
once lets each vocabulary in this package map the same graph differently.

Only the syntax is handled here. Which item is a record, which property is a title and
which namespace means Zotero belongs to the vocabulary module.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from xml.etree import ElementTree

from .namespaces import RDF, local_name, namespace_of, qname

_ABOUT = qname(RDF, "about")
_NODE_ID = qname(RDF, "nodeID")
_RESOURCE = qname(RDF, "resource")
_TYPE = qname(RDF, "type")
_PARSE_TYPE = qname(RDF, "parseType")


@dataclass(frozen=True, kw_only=True)
class Literal:
    """A property value written as text.

    Attributes
    ----------
    text : str
        The text exactly as the document carried it, before any vocabulary trims it.
    """

    text: str


@dataclass(frozen=True, kw_only=True)
class Ref:
    """A property value that points at another subject.

    Attributes
    ----------
    id : str
        The subject's ``rdf:about`` value, its ``rdf:nodeID`` prefixed with ``_:``, or a
        generated blank-node id.
    """

    id: str


#: One property value: either text or a reference to another subject.
Value = Literal | Ref


@dataclass
class Resource:
    """One subject of the document: its identity, types and property values.

    Attributes
    ----------
    id : str
        The URI reference (``rdf:about``), ``_:`` plus the ``rdf:nodeID``, or a generated
        blank-node id.
    types : set of str
        Expanded type names. A typed node element contributes its own name; an
        ``rdf:type`` property contributes the referenced URI.
    properties : dict
        Expanded predicate names onto the values found, in document order. A predicate
        that occurs twice keeps both values.
    """

    id: str
    types: set[str] = field(default_factory=set)
    properties: dict[str, list[Value]] = field(default_factory=dict)


class Graph:
    """Every subject an RDF/XML document declares, in document order.

    A nested node is a subject too, so containers, creator lists and URI identifier nodes
    are all in the graph. The vocabulary decides which subjects are records.

    Attributes
    ----------
    _resources : dict
        Subjects by id, in the order the parser first met them.
    _counter : int
        The next generated blank-node number.
    """

    def __init__(self) -> None:
        self._resources: dict[str, Resource] = {}
        self._counter = 0

    def resource(self, identifier: str) -> Resource:
        """Return the subject with this id, creating it when it is new.

        Parameters
        ----------
        identifier : str
            A URI reference or a ``_:`` blank-node id.

        Returns
        -------
        Resource
            The shared subject, so two statements about one id land on one resource.
        """
        if identifier not in self._resources:
            self._resources[identifier] = Resource(id=identifier)
        return self._resources[identifier]

    def fresh(self) -> Resource:
        """Create a subject for a node that carries no identity.

        Returns
        -------
        Resource
            A new blank node whose id is unique within this graph.
        """
        identifier = f"_:b{self._counter}"
        self._counter += 1
        return self.resource(identifier)

    def get(self, identifier: str) -> Resource | None:
        """Return a subject by id.

        Parameters
        ----------
        identifier : str
            The id as another subject's value spelled it.

        Returns
        -------
        Resource or None
            ``None`` when no subject carries that id.
        """
        return self._resources.get(identifier)

    def all(self) -> list[Resource]:
        """Return every subject in document order.

        Returns
        -------
        list of Resource
            A new list, so a caller may filter it without touching the graph.
        """
        return list(self._resources.values())


def parse_graph(text: str) -> Graph | None:
    """Parse an RDF/XML document into subjects and their property values.

    Parameters
    ----------
    text : str
        The whole document, already decoded.

    Returns
    -------
    Graph or None
        The graph, or ``None`` when the root element is not ``rdf:RDF``. A document that
        is not well-formed raises ``ElementTree.ParseError``, which the reader turns into
        a report line.

    Raises
    ------
    xml.etree.ElementTree.ParseError
        If the document is not well-formed XML.
    """
    root = ElementTree.fromstring(text)
    if namespace_of(root.tag) != RDF or local_name(root.tag) != "RDF":
        return None
    graph = Graph()
    for child in root:
        _read_node(child, graph)
    return graph


def _read_node(element: ElementTree.Element, graph: Graph) -> Resource:
    """Read one node element and its property elements into the graph."""
    about = element.get(_ABOUT)
    node_id = element.get(_NODE_ID)
    if about is not None:
        resource = graph.resource(about)
    elif node_id is not None:
        resource = graph.resource(f"_:{node_id}")
    else:
        resource = graph.fresh()
    if local_name(element.tag) != "Description":
        resource.types.add(element.tag)
    for child in element:
        _read_property(resource, child, graph)
    return resource


def _read_property(subject: Resource, element: ElementTree.Element, graph: Graph) -> None:
    """Read one property element onto its subject."""
    predicate = element.tag
    resource_id = element.get(_RESOURCE)
    if resource_id is not None:
        _add(subject, predicate, Ref(id=resource_id))
        return
    if element.get(_PARSE_TYPE) == "Resource":
        nested = graph.fresh()
        for child in element:
            _read_property(nested, child, graph)
        _add(subject, predicate, Ref(id=nested.id))
        return
    if len(element) > 0:
        for child in element:
            _add(subject, predicate, Ref(id=_read_node(child, graph).id))
        return
    _add(subject, predicate, Literal(text=element.text or ""))


def _add(subject: Resource, predicate: str, value: Value) -> None:
    """Append a value, and record a ``rdf:type`` reference as a type as well."""
    subject.properties.setdefault(predicate, []).append(value)
    if predicate == _TYPE and isinstance(value, Ref):
        subject.types.add(value.id)
