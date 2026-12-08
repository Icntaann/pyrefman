"""Reading and writing BIBFRAME 2.0 RDF/XML, one record per Work.

A BIBFRAME document is a graph: a top-level ``bf:Work`` is linked to the ``bf:Instance``
that realises it by ``bf:hasInstance``, and the Instance carries the publication date and
the identifiers. The importer maps the small core of that graph onto CSL — title, creator,
date, publisher and identifier — imports one record per Work, and counts every element
outside that core once per file so the report names the ontology the record left behind.
The exporter writes that same core back as a Work and the Instance that realises it, so
the file the package writes is a file the package reads.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from pyrefman.core.encoding import read_text
from pyrefman.core.importing import ImportedEntry
from pyrefman.core.model import Reference
from pyrefman.core.selection import Signature

__all__ = ["BibframeExporter", "BibframeImporter", "entries_from_text"]

#: The RDF namespace, which every BIBFRAME document binds to ``rdf``.
RDF_NAMESPACE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
#: The RDFS namespace, where an agent's label lives.
RDFS_NAMESPACE = "http://www.w3.org/2000/01/rdf-schema#"
#: The BIBFRAME 2.0 ontology every mapped element belongs to.
BIBFRAME_NAMESPACE = "http://id.loc.gov/ontologies/bibframe/"
#: The BIBFRAME extension namespace that carries simple place, agent and date literals.
BFLC_NAMESPACE = "http://id.loc.gov/ontologies/bflc/"

#: A namespace onto the prefix the import report uses to name its elements.
_PREFIXES = {
    RDF_NAMESPACE: "rdf",
    RDFS_NAMESPACE: "rdfs",
    BIBFRAME_NAMESPACE: "bf",
    BFLC_NAMESPACE: "bflc",
}

_RDF_ROOT = f"{{{RDF_NAMESPACE}}}RDF"
_RDF_ABOUT = f"{{{RDF_NAMESPACE}}}about"
_RDF_RESOURCE = f"{{{RDF_NAMESPACE}}}resource"
_RDF_TYPE = f"{{{RDF_NAMESPACE}}}type"
_RDF_VALUE = f"{{{RDF_NAMESPACE}}}value"
_RDFS_LABEL = f"{{{RDFS_NAMESPACE}}}label"

#: The document declaration: an ``rdf:RDF`` root that binds the BIBFRAME namespace. A
#: Zotero or Dublin Core RDF file shares the root and the suffix, not the declaration.
_DOCUMENT_SIGNATURE = Signature(
    kind="regex",
    value=(
        r"(?s)\A\s*(?:<\?[^>]*\?>\s*)?<rdf:RDF\b"
        r"""(?=[^>]*xmlns(?::[A-Za-z_][\w.-]*)?\s*=\s*["']https?://id\.loc\.gov/ontologies/bibframe/?["'])"""
    ),
)

#: An EDTF or plain date at the precision a record can keep.
_DATE = re.compile(r"^(?P<year>\d{4})(?:-(?P<month>\d{1,2})(?:-(?P<day>\d{1,2}))?)?")

#: A relator code onto the CSL field it fills. ``cre`` is RDA's creator.
_ROLES = {"aut": "author", "cre": "author", "edt": "editor"}

#: A ``bf:identifiedBy`` child onto its CSL identifier field.
_IDENTIFIERS = {"Isbn": "ISBN", "Issn": "ISSN", "Doi": "DOI"}

#: The reverse of :data:`_IDENTIFIERS`: a CSL field onto the element that carries it, so
#: the exporter writes exactly what the importer reads back.
_IDENTIFIER_ELEMENTS = {field: name for name, field in _IDENTIFIERS.items()}

#: A CSL name field onto the relator code the exporter writes. ``aut`` is RDA's
#: author, the one the importer maps to ``author``.
_ROLE_CODES = {"author": "aut", "editor": "edt"}

#: Elements the importer reads, either as a value or as a container it descends into.
#: Everything else is counted and named in the report, never guessed at.
_MAPPED = frozenset(
    {
        f"{{{BIBFRAME_NAMESPACE}}}{name}"
        for name in (
            "Work",
            "Instance",
            "Title",
            "Contribution",
            "Agent",
            "Role",
            "ProvisionActivity",
            "Isbn",
            "Issn",
            "Doi",
            "title",
            "mainTitle",
            "subtitle",
            "contribution",
            "agent",
            "role",
            "hasInstance",
            "instanceOf",
            "identifiedBy",
            "provisionActivity",
            "date",
        )
    }
    | {
        _RDF_TYPE,
        _RDF_VALUE,
        _RDFS_LABEL,
        f"{{{BFLC_NAMESPACE}}}simplePlace",
        f"{{{BFLC_NAMESPACE}}}simpleAgent",
        f"{{{BFLC_NAMESPACE}}}simpleDate",
    }
)


class BibframeExporter:
    """Writes references as one BIBFRAME RDF/XML document.

    Every reference becomes one ``bf:Work`` and the one ``bf:Instance`` that realises it,
    carrying exactly the elements this package's importer maps back: the title, the
    contributions and their roles, the publication date, publisher and place, and the
    ISBN/ISSN/DOI identifiers. Nothing outside that core is written, so the document the
    exporter writes imports back without a report line about unsupported content.

    Attributes
    ----------
    name : str
        ``"bibframe"``, the format name ``export_to`` asks for.
    extensions : tuple of str
        ``(".rdf",)``.
    """

    name = "bibframe"
    extensions: tuple[str, ...] = (".rdf",)

    def write(self, references: list[Reference], path: Path) -> Path:
        """Write references to one RDF/XML document.

        Parameters
        ----------
        references : list of Reference
            The records to write, in the order given.
        path : pathlib.Path
            The file to write. Overwritten if it exists; UTF-8.

        Returns
        -------
        pathlib.Path
            The file that was written, so a caller can chain or assert on it.
        """
        root = ElementTree.Element(_RDF_ROOT)
        for reference in references:
            _work_element(root, reference)
        ElementTree.indent(root, space="  ")
        for namespace, prefix in _PREFIXES.items():
            ElementTree.register_namespace(prefix, namespace)
        body = ElementTree.tostring(root, encoding="unicode")
        path.write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n{body}\n', encoding="utf-8")
        return path


def _work_element(root: ElementTree.Element, reference: Reference) -> None:
    """Append one Work and the Instance that realises it for a reference."""
    work_id = f"urn:uuid:{reference.id}#Work"
    instance_id = f"urn:uuid:{reference.id}#Instance"
    work = ElementTree.SubElement(root, _bf("Work"), {_RDF_ABOUT: work_id})
    ElementTree.SubElement(work, _RDF_TYPE, {_RDF_RESOURCE: _work_type(reference.type)})
    _title_element(work, reference.title)
    _contribution_elements(work, reference.fields.get("author"), "author")
    _contribution_elements(work, reference.fields.get("editor"), "editor")
    ElementTree.SubElement(work, _bf("hasInstance"), {_RDF_RESOURCE: instance_id})
    instance = ElementTree.SubElement(root, _bf("Instance"), {_RDF_ABOUT: instance_id})
    ElementTree.SubElement(instance, _bf("instanceOf"), {_RDF_RESOURCE: work_id})
    _provision_element(instance, reference)
    _identifier_elements(instance, reference)


def _work_type(item_type: str) -> str:
    """The BIBFRAME type resource a CSL type is one of; a book is the Monograph."""
    name = "Serial" if item_type == "article-journal" else "Monograph"
    return f"{BIBFRAME_NAMESPACE}{name}"


def _title_element(work: ElementTree.Element, title: str) -> None:
    """Write the title as the primary ``bf:Title`` the importer reads."""
    if not title:
        return
    title_element = ElementTree.SubElement(work, _bf("title"))
    title_element = ElementTree.SubElement(title_element, _bf("Title"))
    ElementTree.SubElement(title_element, _bf("mainTitle")).text = title


def _contribution_elements(work: ElementTree.Element, value: object, role: str) -> None:
    """Write a CSL name list as ``bf:Contribution`` elements carrying their relator."""
    if not isinstance(value, list):
        return
    code = _ROLE_CODES[role]
    for name in value:
        if not isinstance(name, dict):
            continue
        label = _name_label(name)
        if not label:
            continue
        contribution = ElementTree.SubElement(work, _bf("contribution"))
        contribution = ElementTree.SubElement(contribution, _bf("Contribution"))
        agent = ElementTree.SubElement(contribution, _bf("agent"))
        agent = ElementTree.SubElement(agent, _bf("Agent"))
        agent_type = "Person" if str(name.get("family") or "").strip() else "Organization"
        ElementTree.SubElement(
            agent, _RDF_TYPE, {_RDF_RESOURCE: f"{BIBFRAME_NAMESPACE}{agent_type}"}
        )
        ElementTree.SubElement(agent, _RDFS_LABEL).text = label
        role_element = ElementTree.SubElement(contribution, _bf("role"))
        ElementTree.SubElement(
            role_element,
            _bf("Role"),
            {_RDF_ABOUT: f"http://id.loc.gov/vocabulary/relators/{code}"},
        )


def _name_label(name: dict[str, Any]) -> str:
    """A CSL name as the ``Family, Given`` label the importer splits back."""
    family = str(name.get("family") or "").strip()
    given = str(name.get("given") or "").strip()
    literal = str(name.get("literal") or "").strip()
    if family and given:
        return f"{family}, {given}"
    return family or literal or given


def _provision_element(instance: ElementTree.Element, reference: Reference) -> None:
    """Write the issued date, publisher and place as ``bf:ProvisionActivity``."""
    date = _date_text(reference)
    publisher = _field_text(reference, "publisher")
    place = _field_text(reference, "publisher-place")
    if not date and not publisher and not place:
        return
    activity = ElementTree.SubElement(instance, _bf("provisionActivity"))
    provision = ElementTree.SubElement(activity, _bf("ProvisionActivity"))
    ElementTree.SubElement(
        provision,
        _RDF_TYPE,
        {_RDF_RESOURCE: f"{BIBFRAME_NAMESPACE}Publication"},
    )
    if date:
        ElementTree.SubElement(
            provision,
            _bf("date"),
            {f"{{{RDF_NAMESPACE}}}datatype": "http://id.loc.gov/datatypes/edtf"},
        ).text = date
    if place:
        ElementTree.SubElement(provision, f"{{{BFLC_NAMESPACE}}}simplePlace").text = place
    if publisher:
        ElementTree.SubElement(provision, f"{{{BFLC_NAMESPACE}}}simpleAgent").text = publisher


def _date_text(reference: Reference) -> str:
    """``issued`` as ``YYYY``, ``YYYY-MM`` or ``YYYY-MM-DD``, the precision it has."""
    issued = reference.fields.get("issued")
    if not isinstance(issued, dict):
        return ""
    parts = issued.get("date-parts")
    if not isinstance(parts, list) or not parts or not isinstance(parts[0], list):
        return ""
    values = [
        part
        for part in parts[0][:3]
        if isinstance(part, int) and not isinstance(part, bool) and part
    ]
    if not values:
        return ""
    text = f"{values[0]:04d}"
    for value in values[1:]:
        text += f"-{value:02d}"
    return text


def _identifier_elements(instance: ElementTree.Element, reference: Reference) -> None:
    """Write each mapped identifier a record carries as its own ``bf:identifiedBy``."""
    for field, element in _IDENTIFIER_ELEMENTS.items():
        value = _field_text(reference, field)
        if not value:
            continue
        block = ElementTree.SubElement(instance, _bf("identifiedBy"))
        identifier = ElementTree.SubElement(block, _bf(element))
        ElementTree.SubElement(identifier, _RDF_VALUE).text = value


def _field_text(reference: Reference, name: str) -> str:
    """A scalar field as stripped text, empty when the record does not carry one."""
    value = reference.fields.get(name)
    if value is None or isinstance(value, bool):
        return ""
    if isinstance(value, str | int | float):
        return str(value).strip()
    return ""


class BibframeImporter:
    """Reads a BIBFRAME RDF/XML document and hands the core CSL-shaped entries.

    Attributes
    ----------
    name : str
        ``"bibframe"``, recorded as the provenance source of every field it produces.
    extensions : tuple of str
        ``(".rdf", ".xml")``.
    signatures : tuple of Signature
        The document declaration: an ``rdf:RDF`` root that binds the BIBFRAME namespace.
    priority : int
        ``0``. A document that also binds Dublin Core is still left to this reader,
        because the Zotero importer excludes a BIBFRAME declaration.
    """

    name = "bibframe"
    extensions: tuple[str, ...] = (".rdf", ".xml")
    signatures: tuple[Signature, ...] = (_DOCUMENT_SIGNATURE,)
    priority = 0

    def sniff(self, head: str) -> bool:
        """Say whether a head is an ``rdf:RDF`` document carrying the BIBFRAME namespace.

        The signature already names the declaration; this heuristic catches the same
        declaration when its namespace sits beyond the root tag, which the signature does
        not look past.

        Parameters
        ----------
        head : str
            The decoded head of the file, at most
            :data:`pyrefman.core.encoding.HEAD_BYTES`.

        Returns
        -------
        bool
            Whether the head names an ``rdf:RDF`` root and the BIBFRAME ontology.
        """
        if re.search(r"<rdf:RDF\b", head) is None:
            return False
        return "id.loc.gov/ontologies/bibframe" in head

    def load(self, path: Path) -> tuple[list[ImportedEntry], list[str]]:
        """Read one BIBFRAME file.

        Parameters
        ----------
        path : pathlib.Path
            The file to read. It is decoded by
            :func:`pyrefman.core.encoding.read_text`, so a BOM or Windows-1252 export
            reads the same way as UTF-8.

        Returns
        -------
        entries : list of ImportedEntry
            One per top-level ``bf:Work`` that carries a title, in document order.
        warnings : list of str
            What was skipped, guessed or left out, with the file name. Elements outside
            the mapped core are counted once per file, not once per occurrence.
        """
        try:
            text = read_text(path)
        except OSError as error:
            return [], [f"{path.name}: unreadable file ({error})"]
        entries, warnings = entries_from_text(text)
        return entries, [f"{path.name}: {warning}" for warning in warnings]


def entries_from_text(text: str) -> tuple[list[ImportedEntry], list[str]]:
    """Parse BIBFRAME RDF/XML that is already text.

    Parameters
    ----------
    text : str
        The whole document, already decoded.

    Returns
    -------
    entries : list of ImportedEntry
        One per top-level ``bf:Work`` that carries a title, in document order. ``key`` is
        empty: BIBFRAME has no mapped citation key, and the manager derives one.
    warnings : list of str
        What was skipped, guessed or left out, without a file name.
        :meth:`BibframeImporter.load` prefixes each line with the name of the file it read.
    """
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError as error:
        return [], [f"not a BIBFRAME document (not well-formed XML: {error})"]
    if root.tag != _RDF_ROOT:
        return [], [f"not a BIBFRAME document (root element is {_qualified(root.tag)})"]
    works = [child for child in root if child.tag == _bf("Work")]
    if not works:
        return [], ["not a BIBFRAME document (no bf:Work element)"]

    instances = _instances_by_id(root)
    unsupported: Counter[str] = Counter()
    for child in root:
        if child.tag not in {_bf("Work"), _bf("Instance")}:
            unsupported[_qualified(child.tag)] += 1
    visited: set[int] = set()
    entries: list[ImportedEntry] = []
    warnings: list[str] = []
    for position, work in enumerate(works, start=1):
        entry, reason = _read_work(work, instances, unsupported, visited)
        if entry is None:
            warnings.append(f"bf:Work {position}: {reason}")
            continue
        entries.append(entry)
    if unsupported:
        found = ", ".join(f"{name} ({count})" for name, count in sorted(unsupported.items()))
        warnings.append(f"element(s) outside the mapped core not imported: {found}")
    return entries, warnings


def _bf(name: str) -> str:
    """A child element name in the BIBFRAME namespace."""
    return f"{{{BIBFRAME_NAMESPACE}}}{name}"


def _local(tag: object) -> str:
    """An element's name without its namespace."""
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1]


def _qualified(tag: object) -> str:
    """An element's name with the prefix the import report uses."""
    if not isinstance(tag, str):
        return ""
    namespace, _, local = tag.rpartition("}")
    prefix = _PREFIXES.get(namespace.lstrip("{"))
    return f"{prefix}:{local}" if prefix else local


def _text(element: ElementTree.Element) -> str:
    """All text under an element, whitespace-collapsed."""
    return " ".join("".join(element.itertext()).split())


def _child_text(element: ElementTree.Element, name: str) -> str:
    """The text of the first direct child with this local name, or empty."""
    for child in element:
        if _local(child.tag) == name:
            return _text(child)
    return ""


def _instances_by_id(root: ElementTree.Element) -> dict[str, ElementTree.Element]:
    """Every ``bf:Instance`` with an identity, so a ``rdf:resource`` link can resolve."""
    index: dict[str, ElementTree.Element] = {}
    for element in root.iter():
        if element.tag != _bf("Instance"):
            continue
        about = element.get(_RDF_ABOUT)
        if about:
            index.setdefault(about, element)
    return index


def _instances_of(
    work: ElementTree.Element, index: dict[str, ElementTree.Element]
) -> list[ElementTree.Element]:
    """The Instances a Work is realised in, nested or linked by ``bf:hasInstance``."""
    found: list[ElementTree.Element] = []
    seen: set[int] = set()

    def add(instance: ElementTree.Element | None) -> None:
        if instance is None or id(instance) in seen:
            return
        seen.add(id(instance))
        found.append(instance)

    for child in work:
        if child.tag != _bf("hasInstance"):
            continue
        for nested in child:
            if nested.tag == _bf("Instance"):
                add(nested)
        add(index.get(child.get(_RDF_RESOURCE) or ""))

    about = work.get(_RDF_ABOUT)
    if about:
        for instance in index.values():
            if _instance_of(instance) == about:
                add(instance)
    return found


def _instance_of(instance: ElementTree.Element) -> str:
    """The Work an Instance says it realises, if it names one."""
    for child in instance:
        if child.tag == _bf("instanceOf"):
            return child.get(_RDF_RESOURCE) or ""
    return ""


def _primary_instance(
    instances: list[ElementTree.Element],
) -> ElementTree.Element | None:
    """The Instance that carries the publication data, or the first one."""
    for instance in instances:
        if _has_date(instance) or _has_identifier(instance):
            return instance
    return instances[0] if instances else None


def _has_date(instance: ElementTree.Element) -> bool:
    """Whether an Instance carries any provision date."""
    for activity in instance:
        if activity.tag != _bf("provisionActivity"):
            continue
        for provision in activity:
            for child in provision:
                if child.tag in {_bf("date"), f"{{{BFLC_NAMESPACE}}}simpleDate"}:
                    return True
    return False


def _has_identifier(instance: ElementTree.Element) -> bool:
    """Whether an Instance identifies itself by an identifier the importer maps."""
    for block in instance:
        if block.tag != _bf("identifiedBy"):
            continue
        if any(_IDENTIFIERS.get(_local(identifier.tag)) for identifier in block):
            return True
    return False


def _read_work(
    work: ElementTree.Element,
    instances: dict[str, ElementTree.Element],
    unsupported: Counter[str],
    visited: set[int],
) -> tuple[ImportedEntry | None, str]:
    """One top-level Work and its Instances as an entry, or the reason it cannot be one."""
    related = _instances_of(work, instances)
    primary = _primary_instance(related)
    title = _title_of(work) or (_title_of(primary) if primary is not None else "")

    for element in (work, *related):
        _collect_unmapped(element, unsupported, visited)

    if not title:
        return None, "no title; skipped"

    authors, editors = _creators_of(work, unsupported)
    fields: dict[str, Any] = {}
    if title:
        fields["title"] = title
    if authors:
        fields["author"] = authors
    if editors:
        fields["editor"] = editors
    for instance in related:
        if "issued" not in fields:
            fields.update(_date_of(instance))
        for name, value in _publisher_of(instance).items():
            fields.setdefault(name, value)
        for name, value in _identifiers_of(instance).items():
            fields.setdefault(name, value)
    for name, value in _identifiers_of(work).items():
        fields.setdefault(name, value)
    return ImportedEntry(key="", type=_type_of(work), fields=fields), ""


def _title_of(element: ElementTree.Element | None) -> str:
    """A Work's or Instance's primary title, a subtitle joined onto it."""
    if element is None:
        return ""
    for child in element:
        if child.tag != _bf("title"):
            continue
        for title in child:
            if title.tag != _bf("Title"):
                continue
            main = _child_text(title, "mainTitle")
            subtitle = _child_text(title, "subtitle")
            if main and subtitle:
                return f"{main}: {subtitle}"
            if main or subtitle:
                return main or subtitle
    return ""


def _creators_of(
    work: ElementTree.Element, unsupported: Counter[str]
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """A Work's authors and editors, as the CSL names its contributions describe."""
    authors: list[dict[str, str]] = []
    editors: list[dict[str, str]] = []
    for child in work:
        if child.tag != _bf("contribution"):
            continue
        for contribution in child:
            if contribution.tag != _bf("Contribution"):
                continue
            code = _role_of(contribution)
            role = _ROLES.get(code, code) if code else "author"
            if role not in {"author", "editor"}:
                unsupported[f"contribution (role={role})"] += 1
                continue
            person = _name_object(_agent_label(contribution))
            if person is None:
                continue
            (editors if role == "editor" else authors).append(person)
    return authors, editors


def _agent_label(contribution: ElementTree.Element) -> str:
    """The label of the agent a Contribution names."""
    for child in contribution:
        if child.tag != _bf("agent"):
            continue
        for agent in child:
            if agent.tag == _bf("Agent"):
                return _child_text(agent, "label") or _text(agent)
    return ""


def _role_of(contribution: ElementTree.Element) -> str:
    """A Contribution's relator code, such as ``aut``; empty when it names none."""
    for child in contribution:
        if child.tag != _bf("role"):
            continue
        for role in child:
            if role.tag != _bf("Role"):
                continue
            about = role.get(_RDF_ABOUT) or ""
            if about:
                return about.rstrip("/").rsplit("/", 1)[-1]
            label = _text(role)
            if label:
                return label.lower()
    return ""


def _name_object(label: str) -> dict[str, str] | None:
    """An agent label as a CSL name: ``Family, Given`` splits, anything else is literal."""
    label = " ".join(label.split())
    if not label:
        return None
    family, separator, given = label.partition(",")
    if separator and family.strip():
        person = {"family": family.strip()}
        if given.strip():
            person["given"] = given.strip()
        return person
    return {"literal": label}


def _date_of(instance: ElementTree.Element | None) -> dict[str, Any]:
    """An Instance's publication date as CSL ``issued``, at the precision it has."""
    if instance is None:
        return {}
    fallback: list[int] | None = None
    for activity in instance:
        if activity.tag != _bf("provisionActivity"):
            continue
        for provision in activity:
            if provision.tag != _bf("ProvisionActivity"):
                continue
            for child in provision:
                if child.tag != _bf("date"):
                    continue
                parts = _date_parts(_text(child))
                if parts is not None:
                    return {"issued": {"date-parts": [parts]}}
            if fallback is None:
                for child in provision:
                    if child.tag == f"{{{BFLC_NAMESPACE}}}simpleDate":
                        fallback = _date_parts(_text(child))
    return {"issued": {"date-parts": [fallback]}} if fallback else {}


def _date_parts(value: str) -> list[int] | None:
    """``YYYY``, ``YYYY-MM`` or ``YYYY-MM-DD`` as CSL date parts."""
    match = _DATE.match(value.strip())
    if match is None:
        return None
    year = int(match.group("year"))
    month = match.group("month")
    day = match.group("day")
    if month is None:
        return [year]
    month_number = int(month)
    if not 1 <= month_number <= 12:
        return [year]
    if day is None:
        return [year, month_number]
    day_number = int(day)
    if not 1 <= day_number <= 31:
        return [year, month_number]
    return [year, month_number, day_number]


def _publisher_of(instance: ElementTree.Element | None) -> dict[str, Any]:
    """An Instance's simple agent and place as publisher and publisher-place."""
    if instance is None:
        return {}
    fields: dict[str, Any] = {}
    for activity in instance:
        if activity.tag != _bf("provisionActivity"):
            continue
        for provision in activity:
            for child in provision:
                if child.tag == f"{{{BFLC_NAMESPACE}}}simpleAgent":
                    value = _text(child)
                    if value:
                        fields.setdefault("publisher", value)
                elif child.tag == f"{{{BFLC_NAMESPACE}}}simplePlace":
                    value = _text(child)
                    if value:
                        fields.setdefault("publisher-place", value)
    return fields


def _identifiers_of(source: ElementTree.Element) -> dict[str, Any]:
    """ISBN, ISSN and DOI on a Work or an Instance, first occurrence of each kind."""
    fields: dict[str, Any] = {}
    for block in source:
        if block.tag != _bf("identifiedBy"):
            continue
        for identifier in block:
            name = _IDENTIFIERS.get(_local(identifier.tag))
            if name is None:
                continue
            value = _value_of(identifier)
            if value:
                fields.setdefault(name, value)
    return fields


def _value_of(identifier: ElementTree.Element) -> str:
    """An identifier's ``rdf:value``, or the element's own text when it has none."""
    for child in identifier:
        if child.tag == _RDF_VALUE:
            value = _text(child)
            if value:
                return value
    return _text(identifier)


def _type_of(work: ElementTree.Element) -> str:
    """The CSL type a Work's RDF types describe; a Work is a book unless it is a serial."""
    for child in work:
        if child.tag != _RDF_TYPE:
            continue
        resource = (child.get(_RDF_RESOURCE) or "").rstrip("/")
        if resource.rsplit("/", 1)[-1] == "Serial":
            return "article-journal"
    return "book"


def _collect_unmapped(
    element: ElementTree.Element, unsupported: Counter[str], visited: set[int]
) -> None:
    """Count elements outside the mapped core, descending only into mapped containers."""
    if id(element) in visited:
        return
    visited.add(id(element))
    for child in element:
        if not isinstance(child.tag, str):
            continue
        if child.tag in _MAPPED:
            _collect_unmapped(child, unsupported, visited)
        else:
            unsupported[_qualified(child.tag)] += 1
