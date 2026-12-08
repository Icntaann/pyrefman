"""Field values the RDF vocabularies share.

Dublin Core, Bibliontology and Zotero all spell a name, a date and an identifier a little
differently, but they turn into the same CSL values. The small readers here keep those
conversions in one place, so a vocabulary module only says which predicate to follow.
"""

from __future__ import annotations

import re
from typing import Any

from .graph import Graph, Literal, Ref, Resource
from .namespaces import FOAF, RDF, qname

#: A person's family name in the FOAF vocabulary.
SURNAME = qname(FOAF, "surname")
#: A person's given name in the FOAF vocabulary.
GIVEN_NAME = qname(FOAF, "givenName")
#: The lower-case spelling some FOAF writers use for a given name.
GIVEN_NAME_LOWER = qname(FOAF, "givenname")
#: A person's unparsed name in the FOAF vocabulary.
FOAF_NAME = qname(FOAF, "name")
#: One item of an RDF sequence, which is how Zotero writes a creator list.
LI = qname(RDF, "li")

_IDENTIFIER_PREFIXES = (("DOI ", "DOI"), ("ISSN ", "ISSN"), ("ISBN ", "ISBN"))


def literal(resource: Resource, predicate: str) -> str:
    """Return the first non-empty literal value of a property, trimmed.

    Parameters
    ----------
    resource : Resource
        The subject whose property is read.
    predicate : str
        The expanded property name, such as ``{http://purl.org/dc/elements/1.1/}title``.

    Returns
    -------
    str
        The text, or an empty string when the property is absent or carries no text.
    """
    for value in resource.properties.get(predicate, []):
        if isinstance(value, Literal):
            text = value.text.strip()
            if text:
                return text
    return ""


def name_from_literal(text: str) -> dict[str, str] | None:
    """Read a ``Family, Given`` literal as a CSL name.

    Parameters
    ----------
    text : str
        A creator written as one string, the form Dublin Core exports use.

    Returns
    -------
    dict or None
        A CSL name with ``family`` and, when present, ``given``. Text without a comma
        becomes a literal name. ``None`` when the text names nobody.
    """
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


def person_from(resource: Resource) -> dict[str, str] | None:
    """Read a FOAF person subject as a CSL name.

    Parameters
    ----------
    resource : Resource
        A subject carrying ``foaf:surname``, ``foaf:givenName`` or ``foaf:name``.

    Returns
    -------
    dict or None
        A CSL name, or ``None`` when the subject names nobody.
    """
    family = literal(resource, SURNAME)
    given = literal(resource, GIVEN_NAME) or literal(resource, GIVEN_NAME_LOWER)
    if family or given:
        parts: dict[str, str] = {}
        if family:
            parts["family"] = family
        if given:
            parts["given"] = given
        return parts
    name = literal(resource, FOAF_NAME)
    if name:
        return {"literal": name}
    return None


def is_person(resource: Resource) -> bool:
    """Say whether a subject names a person rather than a work.

    Parameters
    ----------
    resource : Resource
        One subject of the parsed document.

    Returns
    -------
    bool
        ``True`` for a FOAF person, or for any subject carrying a FOAF name field.
        A person must never become a record of its own.
    """
    if qname(FOAF, "Person") in resource.types:
        return True
    return any(
        predicate in resource.properties
        for predicate in (SURNAME, GIVEN_NAME, GIVEN_NAME_LOWER, FOAF_NAME)
    )


def date_parts(text: str) -> list[int]:
    """Read a date string as CSL date parts.

    Parameters
    ----------
    text : str
        A date in whatever form the vocabulary wrote, such as ``1999-05-01``.

    Returns
    -------
    list of int
        The year, month and day that the text carries, zero parts dropped.
    """
    parts = [int(piece) for piece in re.findall(r"\d+", text)][:3]
    return [part for part in parts if part]


def identifier_text(text: str, fields: dict[str, Any]) -> None:
    """Put a prefixed identifier or a bare URL onto its CSL field.

    Parameters
    ----------
    text : str
        An identifier literal such as ``DOI 10.1000/x`` or a URL.
    fields : dict
        The CSL fields collected so far. A field already present keeps its value.
    """
    value = text.strip()
    for prefix, name in _IDENTIFIER_PREFIXES:
        if value.upper().startswith(prefix):
            identifier = value[len(prefix) :].strip()
            if identifier:
                fields.setdefault(name, identifier)
            return
    if value.startswith(("http://", "https://")):
        fields.setdefault("URL", value)


def ref(resource: Resource, predicate: str) -> Ref | None:
    """Return the first resource reference of a property.

    Parameters
    ----------
    resource : Resource
        The subject whose property is read.
    predicate : str
        The expanded property name.

    Returns
    -------
    Ref or None
        The reference, or ``None`` when the property holds no reference.
    """
    for value in resource.properties.get(predicate, []):
        if isinstance(value, Ref):
            return value
    return None


def ref_resource(resource: Resource, predicate: str, graph: Graph) -> Resource | None:
    """The subject a property points at, or ``None`` when it points nowhere.

    Parameters
    ----------
    resource : Resource
        The subject whose property is read.
    predicate : str
        The expanded property name.
    graph : Graph
        The document, so the reference can be followed.

    Returns
    -------
    Resource or None
        The referenced subject, or ``None`` when the property names no known subject.
    """
    reference = ref(resource, predicate)
    if reference is None:
        return None
    return graph.get(reference.id)


def names_of(value: object, graph: Graph) -> list[dict[str, str]]:
    """The people one creator value names: a literal, a sequence or a person.

    Parameters
    ----------
    value : Literal or Ref
        One creator value from a property. Other values name nobody.
    graph : Graph
        The document, so a sequence or person can be followed.

    Returns
    -------
    list of dict
        The CSL names the value carries, in document order.
    """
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
            names.extend(names_of(item, graph))
        return names
    name = person_from(target)
    return [name] if name is not None else []
