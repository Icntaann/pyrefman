"""The vocabularies an RDF/XML document from Zotero binds, and Clark-notation names.

RDF/XML identifies a name by its namespace URI and local part, not by the prefix a
document happens to bind. The constants here are the namespaces Zotero's export writes;
:func:`qname` turns a pair into the expanded name ElementTree and this package compare.
"""

from __future__ import annotations

#: The RDF syntax namespace, which carries ``about``, ``resource``, ``type`` and ``value``.
RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
#: Zotero's own export vocabulary: the item type, the attachment path, collections.
ZOTERO = "http://www.zotero.org/namespaces/export#"
#: The Bibliontology vocabulary Zotero uses for item classes and author lists.
BIBLIO = "http://purl.org/net/biblio#"
#: The bibliographic ontology (BIBO) that a Bibliontology RDF export is written in.
BIBO = "http://purl.org/ontology/bibo/"
#: Unqualified Dublin Core elements such as ``title``, ``date`` and ``identifier``.
DC = "http://purl.org/dc/elements/1.1/"
#: Qualified Dublin Core terms such as ``isPartOf`` and ``URI``.
DCTERMS = "http://purl.org/dc/terms/"
#: The FOAF vocabulary that carries a creator's family and given name.
FOAF = "http://xmlns.com/foaf/0.1/"
#: PRISM, which carries a container's volume and issue.
PRISM = "http://prismstandard.org/namespaces/1.2/basic/"
#: The RSS link module, used for the link from an item to its attachment.
LINK = "http://purl.org/rss/1.0/modules/link/"

#: The prefixes Zotero's own RDF export binds, so a document written here carries the same
#: names an export from Zotero does. ElementTree declares the ones the document uses.
PREFIXES = {
    "rdf": RDF,
    "z": ZOTERO,
    "bib": BIBLIO,
    "dc": DC,
    "dcterms": DCTERMS,
    "foaf": FOAF,
    "prism": PRISM,
    "link": LINK,
}


def qname(namespace: str, local: str) -> str:
    """Expand a namespace and local name into Clark notation.

    Parameters
    ----------
    namespace : str
        The namespace URI, without braces.
    local : str
        The element or attribute name inside that namespace.

    Returns
    -------
    str
        ``{namespace}local``, the form ElementTree uses for a namespaced tag.
    """
    return f"{{{namespace}}}{local}"


def namespace_of(name: str) -> str:
    """Return the namespace part of an ElementTree tag or attribute name.

    Parameters
    ----------
    name : str
        A Clark-notation name such as ``{http://example.org/ns}title``, or a bare name.

    Returns
    -------
    str
        The URI inside the braces; empty for a name that carries no namespace.
    """
    if name.startswith("{"):
        return name[1:].split("}", 1)[0]
    return ""


def local_name(name: str) -> str:
    """Return the local part of an ElementTree tag or attribute name.

    Parameters
    ----------
    name : str
        A Clark-notation name such as ``{http://example.org/ns}title``, or a bare name.

    Returns
    -------
    str
        The text after the closing brace, or the whole name when it has no namespace.
    """
    return name.rsplit("}", 1)[-1]
